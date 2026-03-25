"""
Copyright 2025 Amazon.com, Inc. or its affiliates. All Rights Reserved.

This is AWS Content subject to the terms of the Customer Agreement
----------------------------------------------------------------------
File content:
    dt Insights WEBSOCKET API constructs
"""

import json

import aws_cdk.aws_apigatewayv2 as _apigw
from aws_cdk import Aws, RemovalPolicy
from aws_cdk import aws_dynamodb as ddb
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as _lambda
from aws_cdk import aws_logs as logs
from aws_cdk.aws_apigatewayv2_authorizers import WebSocketLambdaAuthorizer
from aws_cdk.aws_apigatewayv2_integrations import WebSocketLambdaIntegration
from cdk_nag import NagPackSuppression, NagSuppressions
from constructs import Construct

# https://docs.aws.amazon.com/apigateway/latest/developerguide/websocket-api-logging.html
WEBSOCKET_API_SERVICE_ACCESS_LOGS_FORMATTER = {
    "requestId": "$context.requestId",
    "connectionId": "$context.connectionId",
    "userAgent": "$context.identity.userAgent",
    "sourceIp": "$context.identity.sourceIp",
    "requestTime": "$context.requestTime",
    "status": "$context.status",
}


class dtInsightsWebSocketConstructs(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        stack_name,
        layers: Construct,
        userpool_id: str,
        userpool_client_id: str,
        architecture: _lambda.Architecture,
        python_runtime: _lambda.Runtime,
        **kwargs,
    ):
        super().__init__(scope, construct_id, **kwargs)

        self._architecture = architecture
        self._runtime = python_runtime

        self.stack_name = stack_name
        self.layers = layers

        self.ws_connections_table = ddb.Table(
            self,
            f"{self.stack_name}-ws-connections",
            table_name=f"{self.stack_name}-ws-connections",
            partition_key=ddb.Attribute(name="connectionId", type=ddb.AttributeType.STRING),
            table_class=ddb.TableClass.STANDARD,
            billing_mode=ddb.BillingMode("PAY_PER_REQUEST"),
            removal_policy=RemovalPolicy.DESTROY,
            point_in_time_recovery=True,
        )

        self.ws_connection_role = iam.Role(
            self,
            f"{self.stack_name}-ws-connection-role",
            role_name=f"{self.stack_name}-ws-connection-role",
            assumed_by=iam.CompositePrincipal(
                iam.ServicePrincipal("lambda.amazonaws.com"),
            ),
        )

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

        cloudwatch_access_policy = iam.Policy(
            self,
            f"{self.stack_name}-cloudwatch-access-policy",
            policy_name=f"{self.stack_name}-cloudwatch-access-policy",
            document=cloudwatch_access_docpolicy,
        )

        NagSuppressions.add_resource_suppressions(
            [cloudwatch_access_policy],
            [
                NagPackSuppression(
                    id="AwsSolutions-IAM5",
                    reason="All IAM policies defined in this "
                    "solution"
                    "grant only least-privilege "
                    "permissions. Wild"
                    "card for resources is used only for "
                    "services"
                    "which do not have a resource arn",
                )
            ],
            apply_to_children=True,
        )

        self.ws_connection_role.attach_inline_policy(cloudwatch_access_policy)

        connection_db_docpolicy = iam.PolicyDocument(
            statements=[
                iam.PolicyStatement(
                    actions=[
                        "dynamodb:PutItem",
                        "dynamodb:GetItem",
                        "dynamodb:DeleteItem",
                    ],
                    resources=[
                        self.ws_connections_table.table_arn,
                    ],
                )
            ]
        )
        connection_db_policy = iam.Policy(
            self,
            f"{self.stack_name}-ws-connection-db-policy",
            policy_name=f"{self.stack_name}-ws-connection-db-policy",
            document=connection_db_docpolicy,
        )

        self.ws_connection_role.attach_inline_policy(connection_db_policy)

        ## ********* Connect *********
        self.ws_connect_lambda = _lambda.Function(
            self,
            f"{self.stack_name}-websocket-connect",
            runtime=_lambda.Runtime.NODEJS_20_X,
            architecture=self._architecture,
            code=_lambda.Code.from_asset("./assets/lambda/websocket/connect"),
            handler="app.handler",
            function_name=f"{self.stack_name}-websocket-connect",
            environment={"TABLE_NAME": self.ws_connections_table.table_name},
            role=self.ws_connection_role,
        )

        self.ws_disconnect_lambda = _lambda.Function(
            self,
            f"{self.stack_name}-websocket-disconnect",
            runtime=_lambda.Runtime.NODEJS_20_X,
            architecture=self._architecture,
            code=_lambda.Code.from_asset("./assets/lambda/websocket/disconnect"),
            handler="app.handler",
            function_name=f"{self.stack_name}-websocket-disconnect",
            environment={"TABLE_NAME": self.ws_connections_table.table_name},
            role=self.ws_connection_role,
        )

        self.ws_authenticate = _lambda.Function(
            self,
            f"{self.stack_name}-websocket-authenticate",
            runtime=self._runtime,
            architecture=self._architecture,
            code=_lambda.Code.from_asset("./assets/lambda/websocket/authenticate"),
            handler="authenticate.lambda_handler",
            function_name=f"{self.stack_name}-websocket-authenticate",
            environment={
                "USERPOOL_ID": userpool_id,
                "USERPOOL_CLIENT_ID": userpool_client_id,
            },
            role=self.ws_connection_role,
            layers=[
                self.layers.jwt,
            ],
        )

        authorizer = WebSocketLambdaAuthorizer(
            f"{self.stack_name}-websocket-authorizer",
            handler=self.ws_authenticate,
            identity_source=["route.request.header.Authorization"],
        )

        self.web_socket_api = _apigw.WebSocketApi(
            self,
            f"{self.stack_name}-websocket-api",
            connect_route_options=_apigw.WebSocketRouteOptions(
                authorizer=authorizer,
                integration=WebSocketLambdaIntegration("ConnectIntegration", self.ws_connect_lambda),
            ),
            disconnect_route_options=_apigw.WebSocketRouteOptions(
                integration=WebSocketLambdaIntegration("DisconnectIntegration", self.ws_disconnect_lambda)
            ),
        )

        stage = _apigw.WebSocketStage(
            self,
            f"{self.stack_name}-websocket-api-stage",
            web_socket_api=self.web_socket_api,
            stage_name="Prod",
            auto_deploy=True,
        )

        self.connect_url = f"{self.web_socket_api.api_endpoint}/Prod"

        self.create_service_access_log_group(api_id=self.web_socket_api.api_id)

        stage.node.default_child.add_property_override(
            "AccessLogSettings",
            {
                "DestinationArn": self.log_group.log_group_arn,
                "Format": json.dumps(WEBSOCKET_API_SERVICE_ACCESS_LOGS_FORMATTER),
            },
        )

    def add_route(self, name, lambda_function):
        self.web_socket_api.add_route(
            name,
            integration=WebSocketLambdaIntegration(f"{name}Integration", lambda_function),
        )
        NagSuppressions.add_resource_suppressions(
            [self.web_socket_api],
            [
                NagPackSuppression(
                    id="AwsSolutions-APIG4",
                    reason="WebSocket authorizers in AWS API Gateway can only be "
                    "assigned to the $connect route. This limitation is by design "
                    "because the $connect route is the initial entry point for WebSocket "
                    "connections, where authentication and authorization logic is typically applied. "
                    "Once a connection is established, messages sent to other routes are considered "
                    "to be from an authenticated source, based on the assumption that the initial "
                    "connection was authorized",
                )
            ],
            apply_to_children=True,
        )

    def create_service_access_log_group(self, api_id: str) -> None:
        self.log_group = logs.LogGroup(
            self,
            f"{self.stack_name}-ws-api-log-group",
            log_group_name=f"/{self.stack_name}/apigw/{api_id}",
            removal_policy=RemovalPolicy.DESTROY,
            retention=logs.RetentionDays.TWO_WEEKS,
        )
