from aws_cdk import (
    aws_bedrock as bedrock,
    RemovalPolicy,
    Stack,
    aws_iam as iam,
)
from constructs import Construct


class CreateAgentRole(Construct):

    def __init__(
        self, scope: Construct, construct_id: str, base_name=None, **kwargs
    ) -> None:
        """
        Initialize the agent role construct.
        
        Args:
            scope: The scope in which to create the role
            construct_id: The ID of this construct
            base_name: Base name to use for the role (defaults to stack name)
            kwargs: Additional keyword arguments
        """
        super().__init__(scope, construct_id, **kwargs)

        stk = Stack.of(self)
        _account = stk.account
        _region = stk.region
        _stack_name = stk.stack_name

        if not (base_name):
            base_name = _stack_name

        self.service_role = iam.Role(
            self,
            "Role",
            role_name=f"AgentsRole_{base_name}",
            assumed_by=iam.ServicePrincipal(
                "bedrock.amazonaws.com",
                conditions={
                    "StringEquals": {"aws:SourceAccount": _account},
                    "ArnLike": {
                        "aws:SourceArn": f"arn:aws:bedrock:{_region}:{_account}:agent/*"
                    },
                },
            ),
        )
        # Added support for cross-region inference
        self.service_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=["bedrock:InvokeModel", "bedrock:CreateInferenceProfile"],
                resources=[
                    "arn:aws:bedrock:*::foundation-model/*",
                    "arn:aws:bedrock:*:*:inference-profile/*",
                    "arn:aws:bedrock:*:*:application-inference-profile/*",
                ],
            )
        )

        self.service_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "bedrock:GetInferenceProfile",
                    "bedrock:ListInferenceProfiles",
                    "bedrock:DeleteInferenceProfile",
                    "bedrock:TagResource",
                    "bedrock:UntagResource",
                    "bedrock:ListTagsForResource",
                ],
                resources=[
                    "arn:aws:bedrock:*:*:inference-profile/*",
                    "arn:aws:bedrock:*:*:application-inference-profile/*",
                ],
            )
        )

        self.service_role.add_to_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "bedrock:GetAgentAlias",
                    "bedrock:InvokeAgent",
                ],
                resources=[
                    "arn:aws:bedrock:*:*:agent/*",
                    "arn:aws:bedrock:*:*:agent-alias/*",
                ],
            )
        )

        self.knowledge_base_policy = iam.PolicyStatement(
            effect=iam.Effect.ALLOW,
            actions=["bedrock:Retrieve"],
            resources=[f"arn:aws:bedrock:{_region}:{_account}:knowledge-base/*"],
        )

        self.service_role.add_to_policy(self.knowledge_base_policy)

class Agent(Construct):

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        action_groups,
        agent_name,
        agent_description,
        foundation_model,
        agent_instruction,
        agent_collaboration="DISABLED",
        collaborators=[],
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Agent Execution Role
        self.agent_role = CreateAgentRole(self, "role", base_name=agent_name)
        self.agent_name = agent_name
        self.agent_description = agent_description
        self.agent_instruction = agent_instruction
        self.foundation_model = foundation_model
        self.agent_collaboration = agent_collaboration
        self.agents_collaborators = collaborators

        agent_kwags = dict(
            agent_name=self.agent_name,
            description=self.agent_description,
            auto_prepare=True,
            idle_session_ttl_in_seconds=600,
            skip_resource_in_use_check_on_delete=True,
            agent_resource_role_arn=self.agent_role.service_role.role_arn,
            instruction=self.agent_instruction,
            foundation_model=self.foundation_model,
        )

        if action_groups:
            agent_kwags["action_groups"] = action_groups

        if len(self.agents_collaborators):
            agent_kwags["agent_collaboration"] = self.agent_collaboration
            agent_kwags["agent_collaborators"] = self.agents_collaborators

        self.cfn_agent = bedrock.CfnAgent(self, "Agent", **agent_kwags)
        self.cfn_agent.apply_removal_policy(RemovalPolicy.DESTROY)
        self.cfn_agent.node.add_dependency(self.agent_role.service_role)

    def create_alias(self, alias_name):
        self.cfn_alias = bedrock.CfnAgentAlias(
            self,
            "AgentAlias",
            agent_id=self.cfn_agent.attr_agent_id,
            agent_alias_name=alias_name,
        )
        self.cfn_alias.apply_removal_policy(RemovalPolicy.DESTROY)
        self.cfn_alias.node.add_dependency(self.cfn_agent)
        return self.cfn_alias