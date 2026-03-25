from aws_cdk import (
    Stack,
    Duration,
    RemovalPolicy,
    aws_lambda as lambda_,
    aws_s3 as s3,
    aws_ec2 as ec2,
    aws_secretsmanager as secretsmanager,
    aws_redshift as redshift
)
from constructs import Construct

class RedshiftDdlStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # VPC
        self.vpc = ec2.Vpc(self, "Vpc",
            cidr=self.node.try_get_context("vpc:cidr") or "10.0.0.0/16",
            max_azs=2,
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Private",
                    subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS,
                    cidr_mask=24
                ),
                ec2.SubnetConfiguration(
                    name="Public",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24
                )
            ]
        )

        # Redshift Resources
        self.redshift_security_group = ec2.SecurityGroup(
            self,
            "RedshiftSecurityGroup",
            vpc=self.vpc,
            description="Security group for Redshift cluster"
        )

        self.redshift_subnet_group = redshift.CfnClusterSubnetGroup(
            self,
            "RedshiftSubnetGroup",
            description="Redshift cluster subnet group",
            subnet_ids=[subnet.subnet_id for subnet in self.vpc.private_subnets]
        )
        
        # Secrets Manager for Redshift password
        self.redshift_secret = secretsmanager.Secret(
            self,
            "RedshiftSecret",
            generate_secret_string=secretsmanager.SecretStringGenerator(
                exclude_characters='"\\/@'
            ),
            removal_policy=RemovalPolicy.DESTROY
        )
        
        # Redshift Cluster
        self.redshift_cluster = redshift.CfnCluster(
            self,
            "RedshiftCluster",
            cluster_identifier="dev",
            cluster_type="single-node",
            db_name="dev",
            master_username="admin",
            master_user_password=self.redshift_secret.secret_value.unsafe_unwrap(),
            cluster_subnet_group_name=self.redshift_subnet_group.ref,
            vpc_security_group_ids=[self.redshift_security_group.security_group_id],
            publicly_accessible=False,
            node_type="dc2.8xlarge"
        )

        # S3 bucket for DDL storage
        self.ddl_bucket = s3.Bucket(self, "DDLBucket",
            versioned=True,
            auto_delete_objects=True,
            removal_policy=RemovalPolicy.DESTROY
        )

        # Lambda layer for psycopg2
        psycopg2_layer = lambda_.LayerVersion(self, "Psycopg2Py38Layer",
            code=lambda_.Code.from_asset("./assets/lambda_layer/layer.zip")
        )

        # Lambda Functions
        self.save_ddl_function = lambda_.Function(self, "SaveDDLFunction",
            code=lambda_.Code.from_asset("./assets/lambda_function/save_ddl"),
            handler="index.handler",
            runtime=lambda_.Runtime.PYTHON_3_8,
            layers=[psycopg2_layer],
            environment={
                "DDL_BUCKET": self.ddl_bucket.bucket_name
            },
            memory_size=128,
            timeout=Duration.seconds(30),
            vpc=self.vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnets=self.vpc.private_subnets
            )
        )

        self.execute_ddl_function = lambda_.Function(self, "ExecuteDDLFunction",
            code=lambda_.Code.from_asset("./assets/lambda_function/execute_ddl"),
            handler="index.handler",
            runtime=lambda_.Runtime.PYTHON_3_8,
            layers=[psycopg2_layer],
            memory_size=128,
            timeout=Duration.seconds(30),
            vpc=self.vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnets=self.vpc.private_subnets
            )
        )

        # Grant permissions
        self.ddl_bucket.grant_write(self.save_ddl_function)
        self.ddl_bucket.grant_read(self.execute_ddl_function)
        self.redshift_secret.grant_read(self.save_ddl_function)
        self.redshift_secret.grant_read(self.execute_ddl_function)

        # Allow Lambda functions to connect to Redshift
        self.save_ddl_function.connections.allow_to(
            self.redshift_security_group,
            ec2.Port.tcp(5439),
            "Allow Save DDL Lambda to access Redshift"
        )
        self.execute_ddl_function.connections.allow_to(
            self.redshift_security_group,
            ec2.Port.tcp(5439),
            "Allow Execute DDL Lambda to access Redshift"
        )
