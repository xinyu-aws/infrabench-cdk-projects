import os
from datetime import datetime
from pathlib import Path

from aws_cdk import Aws, CfnOutput, Duration
from aws_cdk import aws_bedrock as bedrock
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from cdk_nag import NagSuppressions

from constructs import Construct


class BedrockAgentConstruct(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        agent_name: str,
        agent_alias_name: str,
        agent_model_id: str,
        agent_description: str,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # set up agent configuration parameters
        self.agent_name = agent_name
        self.agent_description = agent_description
        self.agent_model_id = agent_model_id
        self.agent_model_arn = bedrock.FoundationModel.from_foundation_model_id(
            scope=self,
            _id="AgentModel",
            foundation_model_id=bedrock.FoundationModelIdentifier(agent_model_id),
        ).model_arn
        self.agent_instruction = self._create_agent_instruction()

        # create action group lambda
        self.action_group_function = self._create_action_group_lambda()

        # create agent role
        self.agent_role = self._create_agent_role()

        # Create the agent
        self.cfn_agent = bedrock.CfnAgent(
            self,
            "CfnAgent",
            agent_name=self.agent_name,
            agent_resource_role_arn=self.agent_role.role_arn,
            auto_prepare=True,
            description=f"{self.agent_description} (Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')})",
            foundation_model=self.agent_model_id,
            instruction=self.agent_instruction,
            idle_session_ttl_in_seconds=1800,
            knowledge_bases=[],
            action_groups=[
                bedrock.CfnAgent.AgentActionGroupProperty(
                    action_group_name="TemperatureActionGroup",
                    description="Actions to get temperature",
                    action_group_executor=bedrock.CfnAgent.ActionGroupExecutorProperty(
                        lambda_=self.action_group_function.function_arn
                    ),
                    function_schema=bedrock.CfnAgent.FunctionSchemaProperty(
                        functions=[
                            bedrock.CfnAgent.FunctionProperty(
                                name="get_current_temperature",
                                description="Returns current temperature",
                                parameters={
                                    "city": bedrock.CfnAgent.ParameterDetailProperty(
                                        type="string",
                                        description="City to get the temperature from",
                                        required=True,
                                    )
                                },
                            ),
                            bedrock.CfnAgent.FunctionProperty(
                                name="get_tomorrows_temperature",
                                description="Returns tomorrow's temperature",
                                parameters={
                                    "city": bedrock.CfnAgent.ParameterDetailProperty(
                                        type="string",
                                        description="City to get the temperature from",
                                        required=True,
                                    )
                                },
                            ),
                        ]
                    ),
                )
            ],
        )

        # allow agent to invoke action group lambda
        lambda_.CfnPermission(
            self,
            "BedrockInvocationPermission",
            action="lambda:InvokeFunction",
            function_name=self.action_group_function.function_name,
            principal="bedrock.amazonaws.com",
            source_arn=self.cfn_agent.attr_agent_arn,
        )

        # output agent credentials
        self.cfn_agent_alias = bedrock.CfnAgentAlias(
            self,
            "CfnBedrockAgentAlias",
            agent_alias_name=agent_alias_name,
            agent_id=self.cfn_agent.attr_agent_id,
        )
        self.agent_alias_id = self.cfn_agent_alias.attr_agent_alias_id
        self.agent_id = self.cfn_agent.attr_agent_id

        CfnOutput(self, "AgentId", value=self.agent_id, description="Bedrock Agent ID")

        CfnOutput(self, "AgentAliasId", value=self.agent_alias_id, description="Bedrock Agent Alias")

        # IMPORTANT! To publish an updated version of the agent go the AWS console, pick the alias and choose
        # "Create a new version and associate it to this alias".

    def _create_agent_instruction(self) -> str:
        """
        Create the agent instruction
        """
        return """You are an AI agent, specialized in giving current weather"""

    def _create_agent_role(self) -> iam.Role:
        """
        Create a role for the agent.
        """
        agent_role = iam.Role(
            self,
            "AgentRole",
            assumed_by=iam.ServicePrincipal("bedrock.amazonaws.com"),
            description="Role for bedrock agent",
        )

        # Add custom policies
        agent_role.add_to_policy(iam.PolicyStatement(resources=[self.agent_model_arn], actions=["bedrock:InvokeModel"]))

        agent_role.add_to_policy(
            iam.PolicyStatement(
                actions=["lambda:InvokeFunction"],
                resources=[self.action_group_function.function_arn],
            )
        )

        return agent_role

    def _create_action_group_lambda(self) -> lambda_.Function:
        """
        Create a Lambda function for Action Group
        """

        # Create custom role
        action_group_role = iam.Role(
            self,
            "AgentActionGroupLambdaRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            description="Role for agent action group function",
            inline_policies={
                "CloudWatch": iam.PolicyDocument(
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
                    ],
                ),
            },
        )

        NagSuppressions.add_resource_suppressions(
            action_group_role,
            suppressions=[
                {
                    "id": "AwsSolutions-IAM5",
                    "reason": "Lambda function needs permissions to create and manage its own log groups",
                }
            ],
        )

        # Create the Lambda function
        return lambda_.Function(
            self,
            "AgentGroupLambda",
            description="Lambda function for action group for bedrock agent",
            runtime=lambda_.Runtime.PYTHON_3_13,
            handler="action_group.lambda_handler",
            code=lambda_.Code.from_asset(os.path.join(Path(__file__).parent, "assets/lambda/action_group")),
            timeout=Duration.minutes(1),
            memory_size=1024,
            environment={},
            role=action_group_role,
            runtime_management_mode=lambda_.RuntimeManagementMode.AUTO,
        )
