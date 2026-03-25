"""
Copyright © Amazon.com and Affiliates.
This code is being licensed under the terms of the Amazon Software License available at https://aws.amazon.com/asl/.
"""

from aws_cdk import (
    Duration,
    RemovalPolicy,
)
from aws_cdk import (
    Stack,
)
from aws_cdk import (
    aws_ec2 as ec2,
)
from aws_cdk import (
    aws_iam as iam,
)
from aws_cdk import (
    aws_lambda as _lambda,
)
from aws_cdk import (
    aws_neptune_alpha as neptune,
)
from constructs import Construct
from infra.neptune_construct.layers import NeptuneLambdaLayers


class NeptuneConstruct(Construct):
    def __init__(
        self, scope: Construct, construct_id: str, vpc: ec2.Vpc, **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Network: Create SG for Neptune
        self.neptune_security_group = ec2.SecurityGroup(
            self, "NeptuneSecurityGroup", vpc=vpc
        )
        self.neptune_security_group.add_ingress_rule(
            peer=ec2.Peer.ipv4(vpc.vpc_cidr_block), connection=ec2.Port.tcp(8182)
        )
        self.neptune_security_group.apply_removal_policy(RemovalPolicy.DESTROY)

        # Network: Create a security group for VPC Endpoints
        self.vpc_endpoint_security_group = ec2.SecurityGroup(
            self,
            "VpcEndpointSecurityGroup",
            vpc=vpc,
            description="Security group for VPC Endpoints",
        )
        self.vpc_endpoint_security_group.add_ingress_rule(
            ec2.Peer.ipv4(vpc.vpc_cidr_block), connection=ec2.Port.tcp(443)
        )
        self.vpc_endpoint_security_group.apply_removal_policy(RemovalPolicy.DESTROY)

        # VPC Interface endpoint to Bedrock
        self.bedrock_interface_vpc_endpoint = vpc.add_interface_endpoint(
            "BedrockInterfaceEndpoint",
            service=ec2.InterfaceVpcEndpointAwsService.BEDROCK_RUNTIME,
            private_dns_enabled=True,
            security_groups=[self.vpc_endpoint_security_group],
            subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_ISOLATED),
        )
        self.bedrock_interface_vpc_endpoint.apply_removal_policy(RemovalPolicy.DESTROY)

        # Neptune: Create Serverless Cluster
        self.neptune_cluster = neptune.DatabaseCluster(
            self,
            "NeptuneCluster",
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_ISOLATED
            ),
            instance_type=neptune.InstanceType.SERVERLESS,
            serverless_scaling_configuration=neptune.ServerlessScalingConfiguration(
                min_capacity=1,
                max_capacity=3,
            ),
            security_groups=[self.neptune_security_group],
            instances=1,
            storage_encrypted=True,
            backup_retention=Duration.days(30),
            deletion_protection=True,
            copy_tags_to_snapshot=True,
        )
        self.neptune_cluster.apply_removal_policy(RemovalPolicy.RETAIN)

        # Lambda: Create layers
        self.layers = NeptuneLambdaLayers(self, construct_id)

        # Lambda: Create count_nodes func
        self.count_nodes_lambda = _lambda.Function(
            self,
            "CountNodes",
            runtime=_lambda.Runtime.PYTHON_3_13,
            handler="nodes_counter.index.lambda_handler",
            code=_lambda.Code.from_asset("assets/lambda/functions"),
            layers=[self.layers.gremlin_layer],
            environment={
                "NEPTUNE_ENDPOINT": self.neptune_cluster.cluster_endpoint.hostname,
            },
            timeout=Duration.seconds(60),
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_ISOLATED
            ),
            security_groups=[
                self.neptune_security_group,
                self.vpc_endpoint_security_group,
            ],
            tracing=_lambda.Tracing.ACTIVE,
        )
        self.count_nodes_lambda.apply_removal_policy(RemovalPolicy.DESTROY)

        # IAM: Grant insert-vertices-edges func access to Neptune
        neptune_arn = f"arn:aws:neptune-db:{Stack.of(self).region}:{Stack.of(self).account}:{self.neptune_cluster.cluster_identifier}/*"
        self.count_nodes_lambda.add_to_role_policy(
            iam.PolicyStatement(
                effect=iam.Effect.ALLOW,
                actions=[
                    "neptune-db:connect",
                    "neptune-db:ReadDataViaQuery",
                ],
                resources=[neptune_arn],
            )
        )
