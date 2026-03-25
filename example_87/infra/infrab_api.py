"""
Copyright 2025 Amazon.com, Inc. or its affiliates. All Rights Reserved.

This is AWS Content subject to the terms of the Customer Agreement
----------------------------------------------------------------------
File content:
    dt Insights API constructs
"""

import json

import aws_cdk.aws_apigatewayv2 as _apigw
import aws_cdk.aws_apigatewayv2_integrations as _integrations
from aws_cdk import Aws, Duration, RemovalPolicy
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_dynamodb as ddb
from aws_cdk import aws_ec2 as ec2
from aws_cdk import aws_iam as iam
from aws_cdk import aws_kms as kms
from aws_cdk import aws_lambda as _lambda
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as _s3
from aws_cdk import aws_ssm as ssm
from aws_cdk.aws_apigatewayv2_authorizers import HttpUserPoolAuthorizer
from cdk_nag import NagPackSuppression, NagSuppressions
from constructs import Construct

from infra.constructs.dt_insights_websocket import (
    dtInsightsWebSocketConstructs,
)

# https://docs.aws.amazon.com/apigateway/latest/developerguide/api-gateway-mapping-template-reference.html#context-variable-reference
HTTP_API_SERVICE_ACCESS_LOGS_FORMATTER = {
    "requestId": "$context.requestId",
    "userAgent": "$context.identity.userAgent",
    "sourceIp": "$context.identity.sourceIp",
    "requestTime": "$context.requestTime",
    "httpMethod": "$context.httpMethod",
    "path": "$context.path",
    "status": "$context.status",
    "responseLength": "$context.responseLength",
}

QUERY_BEDROCK_TIMEOUT = 900
LIST_FILES_TIMEOUT = 900


class dtInsightsAPIConstructs(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        stack_name,
        architecture: _lambda.Architecture,
        python_runtime: _lambda.Runtime,
        s3_data_bucket: _s3.Bucket,
        layers: Construct,
        bedrock_region: str,
        config: dict,
        table_flatten_headers: bool = True,
        table_remove_column_headers: bool = True,
        table_duplicate_text_in_merged_cells: bool = True,
        hide_footer_layout: bool = True,
        hide_header_layout: bool = True,
        hide_page_num_layout: bool = True,
        use_table: bool = True,
        mfa_enabled: bool = True,
        access_token_validity: int = 60,
        s3_kms_key: kms.Key = None,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self.config = config
        self.s3_data_bucket = s3_data_bucket
        self.bedrock_region = bedrock_region
        self.table_flatten_headers = table_flatten_headers
        self.table_remove_column_headers = table_remove_column_headers
        self.table_duplicate_text_in_merged_cells = table_duplicate_text_in_merged_cells
        self.hide_footer_layout = hide_footer_layout
        self.hide_header_layout = hide_header_layout
        self.hide_page_num_layout = hide_page_num_layout
        self.use_table = use_table
        self.stack_name = stack_name
        self.layers = layers
        self._architecture = architecture
        self._python_runtime = python_runtime
        self.s3_kms_key = s3_kms_key
        self.prefix = stack_name[:16]
        self.nag_suppressed_resources = []
        self.create_cognito_user_pool(mfa_enabled, access_token_validity)

        self.websocket_construct = dtInsightsWebSocketConstructs(
            self,
            f"{construct_id}-ws",
            stack_name,
            layers,
            self.user_pool.user_pool_id,
            self.user_pool_client.user_pool_client_id,
            architecture=self._architecture,
            python_runtime=self._python_runtime,
        )
        self.ws_api_uri = self.websocket_construct.connect_url
        self.ssm_ws_api_uri = ssm.StringParameter(
            self,
            f"{self.prefix}-SsmWsApiUri",
            parameter_name=f"/{self.stack_name}/ecs/WS_API_URI",
            string_value=self.ws_api_uri,
        )

        ## **************** Create resources ****************
        self.domain_arn = None  # TODO
        self.create_dynamodb()
        self.create_roles()
        self.create_lambda_functions()

        # authorizer = HttpIamAuthorizer()
        authorizer = HttpUserPoolAuthorizer(
            "BooksAuthorizer", self.user_pool, user_pool_clients=[self.user_pool_client]
        )

        self.websocket_construct.add_route("generation", self.genai_lambda)

        # Create the HTTP API with CORS
        http_api = _apigw.HttpApi(
            self,
            f"{stack_name}-http-api",
            default_authorizer=authorizer,
            cors_preflight=_apigw.CorsPreflightOptions(
                allow_methods=[_apigw.CorsHttpMethod.POST],
                allow_origins=["*"],
                max_age=Duration.days(10),
            ),
        )

        http_api.add_routes(
            path="/generate_question",
            methods=[_apigw.HttpMethod.POST],
            integration=_integrations.HttpLambdaIntegration("GenerateQuestionIntegration", handler=self.genai_lambda),
        )
        http_api.add_routes(
            path="/redshift",
            methods=[_apigw.HttpMethod.POST],
            integration=_integrations.HttpLambdaIntegration(
                "RedshiftLambdaIntegration", handler=self.redshift_proxy_lambda
            ),
        )
        http_api.add_routes(
            path="/package_recommend",
            methods=[_apigw.HttpMethod.POST],
            integration=_integrations.HttpLambdaIntegration(
                "PackageLambdaIntegration", handler=self.package_recommend_lambda
            ),
        )
        http_api.add_routes(
            path="/persona_update",
            methods=[_apigw.HttpMethod.POST],
            integration=_integrations.HttpLambdaIntegration(
                "PackageLambdaIntegration", handler=self.persona_update_lambda
            ),
        )

        http_api.add_routes(
            path="/chat_router",
            methods=[_apigw.HttpMethod.POST],
            integration=_integrations.HttpLambdaIntegration(
                "PackageLambdaIntegration", handler=self.chat_router_lambda
            ),
        )

        http_api.add_routes(
            path="/package_rerank",
            methods=[_apigw.HttpMethod.POST],
            integration=_integrations.HttpLambdaIntegration(
                "PackageLambdaIntegration", handler=self.package_rerank_lambda
            ),
        )

        self.api_uri = http_api.api_endpoint
        self.ssm_api_uri = ssm.StringParameter(
            self,
            f"{self.prefix}-SsmApiUri",
            parameter_name=f"/{self.stack_name}/ecs/API_URI",
            string_value=self.api_uri,
        )

        self.create_service_access_log_group(api_id=http_api.api_id)
        http_api.default_stage.node.default_child.access_log_settings = _apigw.CfnStage.AccessLogSettingsProperty(
            destination_arn=self.log_group.log_group_arn,
            format=json.dumps(HTTP_API_SERVICE_ACCESS_LOGS_FORMATTER),
        )

        self.add_nag_suppressions()

    def create_service_access_log_group(self, api_id: str) -> None:
        self.log_group = logs.LogGroup(
            self,
            f"{self.stack_name}-http-api-log-group",
            log_group_name=f"/{self.stack_name}/apigw/{api_id}",
            removal_policy=RemovalPolicy.DESTROY,
            retention=logs.RetentionDays.TWO_WEEKS,
        )

    ## **************** CDK NAG suppressions ****************
    def add_nag_suppressions(self):
        NagSuppressions.add_resource_suppressions(
            self.nag_suppressed_resources,
            [
                NagPackSuppression(
                    id="AwsSolutions-IAM5",
                    reason="All IAM policies defined in this solution grant only least-privilege permissions. Wild card for resources is used only for services which do not have a resource arn",  # noqa: E501
                )
            ],
            apply_to_children=True,
        )

    def create_cognito_user_pool(self, mfa_enabled: bool, access_token_validity: int):
        # Cognito User Pool
        user_pool_common_config = {
            "id": f"{self.prefix}-user-pool",
            "user_pool_name": f"{self.prefix}-user-pool",
            "auto_verify": cognito.AutoVerifiedAttrs(email=True),
            "removal_policy": RemovalPolicy.DESTROY,
            "password_policy": cognito.PasswordPolicy(
                min_length=8,
                require_digits=True,
                require_lowercase=True,
                require_uppercase=True,
                require_symbols=True,
            ),
            "account_recovery": cognito.AccountRecovery.EMAIL_ONLY,
            "advanced_security_mode": cognito.AdvancedSecurityMode.ENFORCED,
        }

        if mfa_enabled:
            user_pool_mfa_config = {
                "mfa": cognito.Mfa.REQUIRED,
                "mfa_second_factor": cognito.MfaSecondFactor(sms=False, otp=True),
            }
            self.user_pool = cognito.UserPool(self, **user_pool_common_config, **user_pool_mfa_config)
        else:
            self.user_pool = cognito.UserPool(self, **user_pool_common_config)

        self.user_pool_client = self.user_pool.add_client(
            "customer-app-client",
            user_pool_client_name=f"{self.prefix}-client",
            generate_secret=False,
            access_token_validity=Duration.minutes(access_token_validity),
            auth_flows=cognito.AuthFlow(user_password=True, user_srp=True),
        )

        self.client_id = self.user_pool_client.user_pool_client_id
        self.user_pool_id = self.user_pool.user_pool_id
        self.ssm_client_id = ssm.StringParameter(
            self,
            f"{self.prefix}-SsmClientId",
            parameter_name=f"/{self.stack_name}/ecs/CLIENT_ID",
            string_value=self.client_id,
        )
        self.ssm_user_pool_id = ssm.StringParameter(
            self,
            f"{self.prefix}-SsmUserPoolId",
            parameter_name=f"/{self.prefix}/ecs/USER_POOL_ID",
            string_value=self.user_pool_id,
        )

    def create_dynamodb(self):
        # Add chat history table
        self.chat_history_table = ddb.Table(
            self,
            f"{self.stack_name}-chat-history",
            table_name=f"{self.stack_name}-chat-history",
            partition_key=ddb.Attribute(name="SessionId", type=ddb.AttributeType.STRING),
            table_class=ddb.TableClass.STANDARD,
            billing_mode=ddb.BillingMode("PAY_PER_REQUEST"),
            removal_policy=RemovalPolicy.DESTROY,
            point_in_time_recovery=True,
        )

        # Add session table
        self.session_table = ddb.Table(
            self,
            f"{self.stack_name}-session",
            table_name=f"{self.stack_name}-session",
            partition_key=ddb.Attribute(name="session_id", type=ddb.AttributeType.STRING),
            table_class=ddb.TableClass.STANDARD,
            billing_mode=ddb.BillingMode("PAY_PER_REQUEST"),
            removal_policy=RemovalPolicy.DESTROY,
            point_in_time_recovery=True,
        )

        # Add new metrics table
        self.metrics_table = ddb.Table(
            self,
            f"{self.stack_name}-metrics",
            table_name=f"{self.stack_name}-metrics",
            partition_key=ddb.Attribute(name="chat_id", type=ddb.AttributeType.STRING),
            sort_key=ddb.Attribute(name="timestamp", type=ddb.AttributeType.STRING),
            table_class=ddb.TableClass.STANDARD,
            billing_mode=ddb.BillingMode("PAY_PER_REQUEST"),
            removal_policy=RemovalPolicy.DESTROY,
            point_in_time_recovery=True,
        )

    ## **************** IAM Permissions ****************
    def create_roles(self):
        ## ********* IAM Roles *********
        self.lambda_generation_role = iam.Role(
            self,
            f"{self.stack_name}-generation-role",
            role_name=f"{self.stack_name}-generation-role",
            assumed_by=iam.CompositePrincipal(
                iam.ServicePrincipal("lambda.amazonaws.com"),
            ),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("AWSLambda_FullAccess"),
            ],
        )
        self.lambda_package_recommend_role = iam.Role(
            self,
            f"{self.stack_name}-package-recommend-role",
            role_name=f"{self.stack_name}-package-recommend-role",
            assumed_by=iam.CompositePrincipal(
                iam.ServicePrincipal("lambda.amazonaws.com"),
            ),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSLambdaBasicExecutionRole"),
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSLambdaVPCAccessExecutionRole"),
            ],
        )
        self.lambda_redshift_proxy_role = iam.Role(
            self,
            f"{self.stack_name}-redshift-proxy-role",
            role_name=f"{self.stack_name}-redshift-proxy-role",
            assumed_by=iam.CompositePrincipal(
                iam.ServicePrincipal("lambda.amazonaws.com"),
            ),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSLambdaBasicExecutionRole"),
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSLambdaVPCAccessExecutionRole"),
            ],
        )

        # Add Redshift permissions
        self.lambda_redshift_proxy_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "redshift:GetClusterCredentials",
                    "redshift-data:ExecuteStatement",
                    "redshift-data:DescribeStatement",
                    "redshift-data:GetStatementResult",
                ],
                resources=["*"],  # You can restrict this to specific Redshift cluster ARN if needed
            )
        )

        ## ********* DynamoDB *********
        ddb_docpolicy = iam.PolicyDocument(
            statements=[
                iam.PolicyStatement(
                    actions=[
                        "dynamodb:PutItem",
                        "dynamodb:GetItem",
                        "dynamodb:DeleteItem",
                        "dynamodb:Query",
                        "dynamodb:UpdateItem",
                    ],
                    resources=[
                        self.chat_history_table.table_arn,
                        self.session_table.table_arn,
                        self.metrics_table.table_arn,
                    ],
                )
            ]
        )
        ddb_policy = iam.Policy(
            self,
            f"{self.stack_name}-model-params-db-policy",
            policy_name=f"{self.stack_name}-model-params-db-policy",
            document=ddb_docpolicy,
        )
        self.lambda_generation_role.attach_inline_policy(ddb_policy)

        ## ********* Cloudwatch *********
        cloudwatch_access_docpolicy = iam.PolicyDocument(
            statements=[
                iam.PolicyStatement(
                    actions=[
                        "logs:CreateLogGroup",
                        "logs:CreateLogStream",
                        "logs:PutLogEvents",
                        "logs:DescribeLogStreams",
                        "logs:PutSubscriptionFilter",
                    ],
                    resources=[f"arn:aws:logs:{Aws.REGION}:{Aws.ACCOUNT_ID}:log-group:*"],
                )
            ]
        )
        self.cloudwatch_access_policy = iam.Policy(
            self,
            f"{self.stack_name}-cloudwatch-access-policy",
            policy_name=f"{self.stack_name}-cloudwatch-access-policy",
            document=cloudwatch_access_docpolicy,
        )
        NagSuppressions.add_resource_suppressions(
            [self.cloudwatch_access_policy],
            [
                NagPackSuppression(
                    id="AwsSolutions-IAM5",
                    reason="All IAM policies defined in this solution grant only least-privilege permissions. Wild"
                    "card for resources is used only for services which do not have a resource arn",
                )
            ],
            apply_to_children=True,
        )
        self.lambda_generation_role.attach_inline_policy(self.cloudwatch_access_policy)
        self.lambda_redshift_proxy_role.attach_inline_policy(self.cloudwatch_access_policy)
        self.lambda_package_recommend_role.attach_inline_policy(self.cloudwatch_access_policy)
        self.nag_suppressed_resources.append(self.cloudwatch_access_policy)

        ## ********* Websocket Invocation *********
        ws_invoke_db_docpolicy = iam.PolicyDocument(
            statements=[
                iam.PolicyStatement(
                    actions=["execute-api:ManageConnections"],
                    resources=[
                        f"arn:aws:execute-api:{Aws.REGION}:{Aws.ACCOUNT_ID}:{self.websocket_construct.web_socket_api.api_id}/*"
                    ],
                )
            ]
        )
        ws_invoke_db_policy = iam.Policy(
            self,
            f"{self.stack_name}-ws-invoke-policy",
            policy_name=f"{self.stack_name}-ws-invoke",
            document=ws_invoke_db_docpolicy,
        )
        self.lambda_generation_role.attach_inline_policy(ws_invoke_db_policy)
        self.nag_suppressed_resources.append(ws_invoke_db_policy)

        ## ********* Bedrock *********
        bedrock_access_docpolicy = iam.PolicyDocument(
            statements=[
                iam.PolicyStatement(
                    actions=[
                        "bedrock:InvokeModel",
                        "bedrock:InvokeModelWithResponseStream",
                    ],
                    resources=["*"],
                )
            ]
        )
        bedrock_access_policy = iam.Policy(
            self,
            f"{self.stack_name}-bedrock-access-policy",
            policy_name=f"{self.stack_name}-bedrock-access-policy",
            document=bedrock_access_docpolicy,
        )
        self.lambda_generation_role.attach_inline_policy(bedrock_access_policy)
        self.nag_suppressed_resources.append(bedrock_access_policy)

        ## ********* KMS *********
        if self.s3_kms_key:
            kms_policy = iam.Policy(
                self,
                f"{self.stack_name}-api-s3-kms-policy",
                policy_name=f"{self.stack_name}-api-s3-kms-policy",
                document=iam.PolicyDocument(
                    statements=[
                        iam.PolicyStatement(
                            actions=[
                                "kms:DescribeKey",
                                "kms:GenerateDataKey",
                                "kms:ReEncrypt",
                                "kms:Decrypt",
                                "kms:Encrypt",
                            ],
                            resources=[self.s3_kms_key.key_arn],
                        )
                    ]
                ),
            )
            self.lambda_generation_role.attach_inline_policy(kms_policy)

        ## ********* S3 *********
        s3_read_write_files_document = iam.PolicyDocument(
            statements=[
                iam.PolicyStatement(
                    actions=[
                        "s3:GetObject*",
                        "s3:GetBucket*",
                        "s3:List*",
                        "s3:PutObject*",
                        "s3:DeleteObject*",
                    ],
                    resources=[
                        "arn:aws:s3:::copyoptadatastatsir",
                        "arn:aws:s3:::copyoptadatastatsir/*",
                        self.s3_data_bucket.bucket_arn,
                        self.s3_data_bucket.bucket_arn + "/*",
                    ],
                    effect=iam.Effect.ALLOW,
                ),
            ]
        )
        self.s3_read_write_files_policy = iam.Policy(
            self,
            f"{self.stack_name}-s3-read-write-policy",
            document=s3_read_write_files_document,
        )
        self.nag_suppressed_resources.append(self.s3_read_write_files_policy)
        self.lambda_generation_role.attach_inline_policy(self.s3_read_write_files_policy)
        self.lambda_redshift_proxy_role.attach_inline_policy(self.s3_read_write_files_policy)

    ## **************** Lambda Functions ****************
    def create_lambda_functions(self):
        # Create VPC from existing Redshift Serverless
        self.vpc = ec2.Vpc.from_lookup(
            self,
            f"{self.stack_name}-ExistingVPC",
            vpc_id=self.config["redshift"]["vpc_id"],
        )

        # Create security group for Lambda functions
        self.lambda_security_group = ec2.SecurityGroup(
            self,
            f"{self.stack_name}-lambda-sg",
            vpc=self.vpc,
            description="Security group for Lambda functions",
            allow_all_outbound=True,
        )

        ## ********* Generation *********
        self.genai_lambda = _lambda.DockerImageFunction(
            self,
            f"{self.stack_name}-genai-lambda",
            code=_lambda.DockerImageCode.from_image_asset(directory="./assets/lambda/backend/genai_dt_insights"),
            function_name=f"{self.stack_name}-genai",
            memory_size=3008,
            timeout=Duration.seconds(QUERY_BEDROCK_TIMEOUT),
            environment={
                "STACK_NAME": self.stack_name,
                "BUCKET_NAME": self.s3_data_bucket.bucket_name,
                "BEDROCK_REGION": self.bedrock_region,
                "CHAT_TABLE_NAME": self.chat_history_table.table_name,
                "SESSION_TABLE_NAME": self.session_table.table_name,
                "METRICS_TABLE_NAME": self.metrics_table.table_name,
            },
            role=self.lambda_generation_role,
            tracing=_lambda.Tracing.ACTIVE,
        )

        self.genai_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=["xray:PutTraceSegments", "xray:PutTelemetryRecords"],
                resources=["*"],
            )
        )

        ## ********* Redshift Database handler *********
        self.redshift_proxy_lambda = _lambda.Function(
            self,
            f"{self.stack_name}-redshift-proxy-lambda",
            function_name=f"{self.stack_name}-redshift-proxy-lambda",
            runtime=_lambda.Runtime.PYTHON_3_12,
            timeout=Duration.minutes(2),
            code=_lambda.Code.from_asset("assets/lambda/backend/redshift_proxy"),
            handler="proxy.lambda_handler",
            layers=[self.layers.psycopg2, self.layers.aws_cdk_xray],
            vpc=self.vpc,
            environment={
                "REDSHIFT_USER": self.config["redshift"]["user"],
                "REDSHIFT_PASS": self.config["redshift"]["password"],
                "REDSHIFT_HOST": self.config["redshift"]["host"],
            },
            vpc_subnets=ec2.SubnetSelection(one_per_az=True),
            allow_public_subnet=True,
            security_groups=[self.lambda_security_group],
            role=self.lambda_redshift_proxy_role,
            tracing=_lambda.Tracing.ACTIVE,
        )

        self.redshift_proxy_lambda.add_to_role_policy(
            iam.PolicyStatement(
                actions=["xray:PutTraceSegments", "xray:PutTelemetryRecords"],
                resources=["*"],
            )
        )

        ## ********* Package Recommend *********
        self.package_recommend_lambda = _lambda.Function(
            self,
            f"{self.stack_name}-package-recommend",
            function_name=f"{self.stack_name}-package-recommend",
            runtime=_lambda.Runtime.PYTHON_3_12,
            timeout=Duration.minutes(2),
            code=_lambda.Code.from_asset("./assets/lambda/backend/package_recommend"),
            layers=[self.layers.pydantic, self.layers.persona_layer],
            handler="handler.lambda_handler",
            vpc=self.vpc,
            vpc_subnets=ec2.SubnetSelection(one_per_az=True),
            allow_public_subnet=True,
            security_groups=[self.lambda_security_group],
            role=self.lambda_package_recommend_role,
        )

        ## ********* Persona Update *********
        self.persona_update_lambda = _lambda.Function(
            self,
            f"{self.stack_name}-persona-update-lambda",
            runtime=self._python_runtime,
            architecture=self._architecture,
            code=_lambda.Code.from_asset("./assets/lambda/backend/persona_update"),
            layers=[self.layers.pydantic],
            handler="handler.lambda_handler",
            function_name=f"{self.stack_name}-persona-update",
            memory_size=3008,
            timeout=Duration.seconds(QUERY_BEDROCK_TIMEOUT),
            environment={"BEDROCK_REGION": self.bedrock_region},
            role=self.lambda_generation_role,  # TODO separate as needed
        )

        ## ********* Chat Router *********
        self.chat_router_lambda = _lambda.Function(
            self,
            f"{self.stack_name}-chat_router-lambda",
            runtime=self._python_runtime,
            architecture=self._architecture,
            code=_lambda.Code.from_asset("./assets/lambda/backend/chat_router"),
            layers=[self.layers.pydantic],
            handler="handler.lambda_handler",
            function_name=f"{self.stack_name}-chat-router",
            memory_size=3008,
            timeout=Duration.seconds(QUERY_BEDROCK_TIMEOUT),
            environment={"BEDROCK_REGION": self.bedrock_region},
            role=self.lambda_generation_role,  # TODO separate as needed
        )

        ## ********* Rank Packages *********
        self.package_rerank_lambda = _lambda.Function(
            self,
            f"{self.stack_name}-package_rerank-lambda",
            runtime=self._python_runtime,
            architecture=self._architecture,
            code=_lambda.Code.from_asset("./assets/lambda/backend/package_rerank"),
            layers=[self.layers.pydantic, self.layers.persona_layer],
            handler="handler.lambda_handler",
            function_name=f"{self.stack_name}-package-rerank",
            memory_size=3008,
            timeout=Duration.seconds(QUERY_BEDROCK_TIMEOUT),
            environment={"BEDROCK_REGION": self.bedrock_region},
            role=self.lambda_generation_role,  # TODO separate as needed
        )
