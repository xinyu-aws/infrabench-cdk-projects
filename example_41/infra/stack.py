"""
AWS CDK Stack that creates a web application infrastructure including S3, DynamoDB, Lambda, 
ECS Fargate, and Application Load Balancer resources.
"""

from aws_cdk import (
    Stack,
    aws_s3 as s3,
    aws_lambda as lambda_,
    aws_dynamodb as dynamodb,
    aws_ec2 as ec2,
    aws_ecs as ecs,
    aws_elasticloadbalancingv2 as elbv2,
    RemovalPolicy,
    CfnOutput,
    Tags
)
from constructs import Construct
from pathlib import Path
import os
from aws_cdk.aws_ecr_assets import DockerImageAsset


class ApplicationStack(Stack):
    """
    Main application stack that sets up the complete infrastructure.
    
    Attributes:
        prefix (str): Stack identifier used for naming resources
        ecs_cpu (int): CPU units for ECS tasks
        ecs_memory (int): Memory limit for ECS tasks
        ip_address_allowed (list): List of allowed IP addresses
    """

    def __init__(self, scope: Construct, id: str, **kwargs) -> None:
        super().__init__(scope, id, **kwargs)

        # Initialize default configuration
        self.prefix = id
        self.ecs_cpu = 256
        self.ecs_memory = 512
        self.ip_address_allowed = []
        
        # Create core infrastructure components
        self._create_storage_resources()
        self.docker_asset = self.build_docker_push_ecr()
        self.vpc = self.create_webapp_vpc()
        self.cluster, self.alb = self.create_ecs_and_alb()
        
        # Create and configure Lambda function
        self._setup_lambda_function()
        
        # Create outputs
        self._create_stack_outputs()
        
        # Add tags
        Tags.of(self).add("StackName", id)

    def _create_storage_resources(self):
        """Creates S3 bucket and DynamoDB table for the application."""
        
        # Create S3 Bucket with versioning and encryption
        self.bucket = s3.Bucket(
            self, 'ApplicationBucket',
            versioned=True,
            encryption=s3.BucketEncryption.S3_MANAGED,
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True
        )

        # Create DynamoDB table for application logging
        self.log_table = dynamodb.Table(
            self, 'LoggingTable',
            partition_key=dynamodb.Attribute(
                name='id',
                type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name='timestamp',
                type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.DESTROY
        )

    def build_docker_push_ecr(self) -> DockerImageAsset:
        """
        Builds and pushes Docker image to ECR.
        
        Returns:
            DockerImageAsset: The created Docker image asset
        """
        return DockerImageAsset(
            self,
            "StreamlitImg",
            directory=os.path.join(Path(__file__).parent.parent, "assets/streamlit"),
        )

    def create_webapp_vpc(self) -> ec2.Vpc:
        """
        Creates VPC with necessary security groups for the web application.
        
        Returns:
            ec2.Vpc: The created VPC
        """
        
        # Create VPC with 2 AZs
        vpc = ec2.Vpc(
            self,
            "WebappVpc",
            ip_addresses=ec2.IpAddresses.cidr("10.0.0.0/16"),
            max_azs=2,
            vpc_name=f"{self.prefix}-vpc",
            nat_gateways=1,
        )

        # Create and configure security groups
        self.ecs_security_group = ec2.SecurityGroup(
            self,
            "SecurityGroupECS",
            vpc=vpc,
            security_group_name=f"{self.prefix}-ecs-sg",
        )
        self.ecs_security_group.add_ingress_rule(
            peer=self.ecs_security_group,
            connection=ec2.Port.all_traffic(),
            description="Internal traffic within Security Group",
        )

        # ALB Security Group
        self.alb_security_group = ec2.SecurityGroup(
            self,
            "SecurityGroupALB",
            vpc=vpc,
            security_group_name=f"{self.prefix}-alb-sg",
        )
        self.alb_security_group.add_ingress_rule(
            peer=self.alb_security_group,
            connection=ec2.Port.all_traffic(),
            description="Internal traffic within Security Group",
        )

        # Allow ALB to ECS traffic
        self.ecs_security_group.add_ingress_rule(
            peer=self.alb_security_group,
            connection=ec2.Port.tcp(8501),
            description="ALB to ECS traffic",
        )
        return vpc


    def create_ecs_and_alb(self) -> tuple[ecs.Cluster, elbv2.ApplicationLoadBalancer]:
        """
        Creates ECS cluster and Application Load Balancer.
        
        Returns:
            tuple: (ECS Cluster, Application Load Balancer)
        """
        # Create ECS cluster
        cluster = ecs.Cluster(
            self, 
            "Cluster", 
            enable_fargate_capacity_providers=True, 
            vpc=self.vpc
        )

        # Create ALB
        alb = self._create_alb()
        
        # Create and configure Fargate service
        self._create_fargate_service(cluster, alb)

        return cluster, alb

    def _create_alb(self) -> elbv2.ApplicationLoadBalancer:
        """Creates and configures Application Load Balancer."""
        return elbv2.ApplicationLoadBalancer(
            self,
            f"{self.prefix}-alb",
            vpc=self.vpc,
            internet_facing=True,
            load_balancer_name=f"{self.prefix}-alb",
            security_group=self.alb_security_group,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC),
        )

    def _create_fargate_service(self, cluster: ecs.Cluster, alb: elbv2.ApplicationLoadBalancer):
        """
        Creates and configures Fargate service with task definition.
        
        Args:
            cluster: ECS cluster to create service in
            alb: Application Load Balancer to attach service to
        """
        # Create task definition
        task_definition = self._create_task_definition()
        
        # Create Fargate service
        service = ecs.FargateService(
            self,
            "ECSService",
            cluster=cluster,
            task_definition=task_definition,
            service_name=f"{self.prefix}-service",
            security_groups=[self.ecs_security_group],
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
        )

        # Configure ALB listener and target group
        self._configure_alb_routing(alb, service)

    def _create_task_definition(self) -> ecs.FargateTaskDefinition:
        """Creates Fargate task definition with container configuration."""
        task_definition = ecs.FargateTaskDefinition(
            self,
            "WebappTaskDef",
            memory_limit_mib=self.ecs_memory,
            cpu=self.ecs_cpu,
        )

        task_definition.add_container(
            "WebContainer",
            image=ecs.ContainerImage.from_docker_image_asset(self.docker_asset),
            port_mappings=[ecs.PortMapping(container_port=8501, protocol=ecs.Protocol.TCP)],
            environment={
                "BUCKET_NAME": self.bucket.bucket_name,
                "TABLE_NAME": self.log_table.table_name
            },
            logging=ecs.LogDrivers.aws_logs(stream_prefix="WebContainerLogs"),
        )

        return task_definition

    def _configure_alb_routing(self, alb: elbv2.ApplicationLoadBalancer, service: ecs.FargateService):
        """Configures ALB listener and target group."""
        listener = alb.add_listener(
            f"{self.prefix}-http-listener",
            port=80,
            open=True
        )

        listener.add_targets(
            f"{self.prefix}-tg",
            target_group_name=f"{self.prefix}-tg",
            port=8501,
            protocol=elbv2.ApplicationProtocol.HTTP,
            targets=[service],
        )

    def _setup_lambda_function(self):
        """Creates and configures Lambda function with necessary permissions."""
        lambda_function = lambda_.Function(
            self, 'ApplicationFunction',
            runtime=lambda_.Runtime.PYTHON_3_9,
            handler='index.handler',
            code=lambda_.Code.from_asset("assets/lambda"),
            environment={
                'BUCKET_NAME': self.bucket.bucket_name,
                'TABLE_NAME': self.log_table.table_name
            }
        )

        # Grant permissions
        self.bucket.grant_read_write(lambda_function)
        self.log_table.grant_write_data(lambda_function)

    def _create_stack_outputs(self):
        """Creates CloudFormation outputs for important resource information."""
        self.alb_dns_name = CfnOutput(
            self, 
            id="AlbDnsName", 
            value=self.alb.load_balancer_dns_name
        )

        CfnOutput(
            self, 'BucketName',
            value=self.bucket.bucket_name,
            description='The name of the S3 bucket'
        )

        CfnOutput(
            self, 'TableName',
            value=self.log_table.table_name,
            description='The name of the DynamoDB table'
        )
