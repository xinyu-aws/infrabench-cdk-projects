
import os
from pathlib import Path
from aws_cdk import (
    aws_rds as rds,
    aws_ec2 as ec2,
    aws_s3 as s3,
    aws_iam as iam,
    aws_logs as logs,
    aws_lambda as lambda_,
    RemovalPolicy,
    CfnOutput,
    Duration,
    Stack,
    aws_events as events,
    aws_events_targets as targets,
)
from aws_cdk import custom_resources as cr
from constructs import Construct
from cdk_nag import NagSuppressions

class FeedbackDatabaseConstruct(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        source_bucket_name: str,
        source_path: str,
        feedback_table_name: str,
        layers: Construct,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.construct_id = construct_id
        self.source_bucket_name = source_bucket_name
        self.source_path = source_path
        self.feedback_table_name = feedback_table_name

        # Create VPC
        self.vpc = ec2.Vpc(
            self, "FeedbackDBVPC",
            max_azs=2,
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Isolated",
                    subnet_type=ec2.SubnetType.PRIVATE_ISOLATED,
                    cidr_mask=24
                )
            ],
            nat_gateways=0
        )

        # Create VPC Flow Logs
        self.vpc.add_flow_log("VPCFlowLogs",
            destination=ec2.FlowLogDestination.to_cloud_watch_logs(),
            traffic_type=ec2.FlowLogTrafficType.ALL,
            retention=logs.RetentionDays.ONE_MONTH
        )

        # Add VPC Endpoints
        self.vpc.add_gateway_endpoint("S3Endpoint",
            service=ec2.GatewayVpcEndpointAwsService.S3
        )
        self.vpc.add_interface_endpoint("SecretsManagerEndpoint",
            service=ec2.InterfaceVpcEndpointAwsService.SECRETS_MANAGER
        )

        # Create route tables for isolated subnets
        for subnet in self.vpc.isolated_subnets:
            route_table = ec2.RouteTable(
                self, f"IsolatedRouteTable-{subnet.availability_zone}",
                vpc=self.vpc,
                associated_layer=ec2.SubnetSelection(subnets=[subnet])
            )
            route_table.add_route("S3Route",
                destination_cidr_block="0.0.0.0/0",
                target=ec2.GatewayVpcEndpoint(self.vpc.vpc_gateway_attachments[0].gateway_id)
            )

        # Create security group for the database
        self.db_security_group = ec2.SecurityGroup(
            self, "DatabaseSecurityGroup",
            vpc=self.vpc,
            description="Security group for Aurora database",
            allow_all_outbound=False
        )

        # Create parameter groups for initialization
        cluster_parameter_group = rds.ParameterGroup(
            self, "ClusterParameterGroup",
            engine=rds.DatabaseClusterEngine.aurora_postgres(
                version=rds.AuroraPostgresEngineVersion.VER_15_10
            ),
            parameters={
                "rds.allowed_extensions": "vector,aws_s3,aws_commons",
                "statement_timeout": "1800000"
            }
        )

        self.database_name = "feedback_db"

        # Create Aurora Serverless v2 cluster
        self.db_cluster = rds.DatabaseCluster(
            self, "FeedbackDB",
            engine=rds.DatabaseClusterEngine.aurora_postgres(
                version=rds.AuroraPostgresEngineVersion.VER_15_10
            ),
            vpc=self.vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_ISOLATED
            ),
            security_groups=[self.db_security_group],
            writer=rds.ClusterInstance.serverless_v2("Writer"),
            default_database_name=self.database_name,
            parameter_group=cluster_parameter_group,
            serverless_v2_min_capacity=0.5,
            serverless_v2_max_capacity=1,
            enable_data_api=True,
            # Security configurations
            iam_authentication=True,
            deletion_protection=True,
            port=5433,
            storage_encrypted=True,
            backup=rds.BackupProps(
                retention=Duration.days(7),
                preferred_window="03:00-04:00"
            )
        )

        self.db_cluster.add_rotation_single_user()
        self.init_function = self._create_init_lambda(layers)

        # Output important information
        CfnOutput(self, "ClusterEndpoint",
            value=self.db_cluster.cluster_endpoint.hostname,
            description="Aurora Cluster Endpoint"
        )
        CfnOutput(self, "SecretArn",
            value=self.db_cluster.secret.secret_arn,
            description="Aurora Secret ARN"
        )
        CfnOutput(self, "DatabaseName",
            value=self.database_name,
            description="Aurora Feedback Database Name"
        )
        
        # Store references for future use
        self.secret = self.db_cluster.secret
        self.cluster_endpoint = self.db_cluster.cluster_endpoint
        self.db_inti_function_trigger = self._create_db_init_trigger()

    def _create_init_lambda(self, layers: Construct) -> lambda_.Function:
        """
        Create a Lambda function to initialize the database.
        """
        # Create custom role
        init_role = iam.Role(
            self,
            "DBInitRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            description="Role for DB initialization Lambda function"
        )

        # Add basic Lambda execution policy
        init_role.add_managed_policy(
            iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSLambdaVPCAccessExecutionRole")
        )

        # Add X-Ray permissions
        init_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "xray:PutTraceSegments",
                    "xray:PutTelemetryRecords"
                ],
                resources=["*"]
            )
        )

        # Add custom policies
        init_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "secretsmanager:GetSecretValue"
                ],
                resources=[self.db_cluster.secret.secret_arn]
            )
        )

        # Add S3 read permissions
        init_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "s3:GetObject",
                    "s3:ListBucket"
                ],
                resources=[
                    f"arn:aws:s3:::{self.source_bucket_name}",
                    f"arn:aws:s3:::{self.source_bucket_name}/*"
                ]
            )
        )

        # Add CloudWatch Logs permissions
        init_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "logs:CreateLogGroup",
                    "logs:CreateLogStream",
                    "logs:PutLogEvents"
                ],
                resources=[
                    f"arn:aws:logs:{Stack.of(self).region}:{Stack.of(self).account}:log-group:/aws/lambda/*"
                ]
            )
        )

        # Create security group for the Lambda
        self.lambda_security_group = ec2.SecurityGroup(
            self, "LambdaSecurityGroup",
            vpc=self.vpc,
            description="Security group for Lambda functions",
            allow_all_outbound=True  # Allow Lambda to reach Secrets Manager
        )

        # Allow Lambda to access the database
        self.db_security_group.add_ingress_rule(
            peer=self.lambda_security_group,
            connection=ec2.Port.tcp(5433),
            description="Allow Lambda to access database"
        )

        # Create the Lambda function
        init_function = lambda_.Function(
            self,
            "DBInit",
            description="Lambda function to initialize the database with data from S3",
            runtime=lambda_.Runtime.PYTHON_3_13,
            handler="db_init.lambda_handler",
            code=lambda_.Code.from_asset(
                os.path.join(
                    Path(__file__).parent.parent.parent,
                    "assets/lambda/functions"
                )
            ),
            timeout=Duration.minutes(15),
            memory_size=1024,
            environment={
                "DB_SECRET_ARN": self.db_cluster.secret.secret_arn,
                "POWERTOOLS_SERVICE_NAME": "db-init",
                "SOURCE_BUCKET_NAME": self.source_bucket_name,
                "SOURCE_PATH": self.source_path,
                "FEEDBACK_TABLE_NAME": self.feedback_table_name
            },
            layers=[
                layers.psycopg2_layer,
                layers.source_data_processing_layer,
                layers.aws_lambda_powertools_layer
            ],
            role=init_role,
            vpc=self.vpc,
            security_groups=[self.lambda_security_group],
            runtime_management_mode=lambda_.RuntimeManagementMode.AUTO,
            tracing=lambda_.Tracing.ACTIVE  # Enable X-Ray tracing
        )

        # Add NAG suppressions
        NagSuppressions.add_resource_suppressions(
            init_role,
            [
                {
                    "id": "AwsSolutions-IAM5",
                    "reason": "Lambda needs X-Ray permissions to send traces",
                    "appliesTo": ["Resource::*"]
                }
            ]
        )
        return init_function
    

    # create a function which triggers DB init function
    def _create_db_init_trigger(self):
        """Create Event Bridge Trigger for Db init function"""
        events_role = iam.Role(
            self,
            "DBInitFunction",
            assumed_by=iam.ServicePrincipal("events.amazonaws.com"),
        )

        # Add permission to invoke Step Function
        events_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=["lambda:InvokeFunction"],
                resources=[self.init_function.function_arn]
            )
        )

        # Create EventBridge rule
        rule = events.Rule(
            self,
            "LoadFeedbacktoDB",
            event_pattern=events.EventPattern(
                source=["aws.s3"],
                detail_type=["Object Created"],
                detail={
                    "bucket": {
                        "name": [self.source_bucket_name]
                    },
                    "object": {
                        "key": [{
                            "wildcard": f"{self.source_path}/*/{self.feedback_table_name}.csv"
                        }]
                        }
                    }
                
            )
        )

        # Add Step Function as target
        rule.add_target(
            targets.LambdaFunction(
                self.init_function
            )
        )
        
