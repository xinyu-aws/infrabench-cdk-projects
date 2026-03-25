import os
import pytest
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import json

# Import all the stacks from the app
from cdk_stacks import (
  ALBLangfuseWebStack,
  AuroraPostgresqlStack,
  ECRStack,
  ECSClusterStack,
  ECSTaskClickhouseStack,
  ECSFargateServiceClickhouseStack,
  EFSStack,
  ECSTaskLangfuseWebStack,
  ECSTaskLangfuseWorkerStack,
  ECSFargateServiceLangfuseWebStack,
  ECSFargateServiceLangfuseWorkerStack,
  RedisClusterStack,
  S3BucketStack,
  ServiceDiscoveryStack,
  VpcStack
)

class LangfuseAppTestEnvironment:
    """Helper class to set up the entire application stack for testing"""
    
    def __init__(self):
        # Create the app with context values
        self.app = cdk.App(context={
            "ecr": [
                {
                    "repository_name": "langfuse-web",
                    "docker_image_name": "langfuse/langfuse",
                    "tag": "3"
                },
                {
                    "repository_name": "langfuse-worker",
                    "docker_image_name": "langfuse/langfuse-worker",
                    "tag": "3"
                },
                {
                    "repository_name": "clickhouse",
                    "docker_image_name": "clickhouse",
                    "tag": "24.12.3.47"
                }
            ],
            "private_dns_namespace_name": "langfuse.local",
            "db_cluster_name": "langfuse-db",
            "ecs_cluster_name": "langfuse_example",
            "langfuse_worker_desired_count": 1,
            "langfuse_worker_env": {
                "NODE_ENV": "production",
                "SALT": "test-salt",
                "ENCRYPTION_KEY": "test-encryption-key",
                "TELEMETRY_ENABLED": "true",
                "LANGFUSE_ENABLE_EXPERIMENTAL_FEATURES": "true"
            },
            "langfuse_web_env": {
                "NODE_ENV": "production",
                "NEXTAUTH_SECRET": "test-secret",
                "SALT": "test-salt",
                "ENCRYPTION_KEY": "test-encryption-key",
                "HOSTNAME": "0.0.0.0",
                "LANGFUSE_S3_MEDIA_DOWNLOAD_URL_EXPIRY_SECONDS": "604800",
                "TELEMETRY_ENABLED": "true",
                "LANGFUSE_ENABLE_EXPERIMENTAL_FEATURES": "true",
                "LANGFUSE_SDK_CI_SYNC_PROCESSING_ENABLED": "false",
                "LANGFUSE_READ_FROM_POSTGRES_ONLY": "false",
                "LANGFUSE_READ_FROM_CLICKHOUSE_ONLY": "true",
                "LANGFUSE_RETURN_FROM_CLICKHOUSE": "true"
            }
        })
        
        self.env = cdk.Environment(account="123456789012", region="us-east-1")
        
        # Create all stacks in the same order as app.py
        self.ecr_stack = ECRStack(self.app, "TestECRStack", env=self.env)
        
        self.vpc_stack = VpcStack(self.app, "TestVpcStack", env=self.env)
        self.vpc_stack.add_dependency(self.ecr_stack)
        
        self.langfuse_web_alb_stack = ALBLangfuseWebStack(self.app, "TestALBStack",
            self.vpc_stack.vpc,
            env=self.env
        )
        self.langfuse_web_alb_stack.add_dependency(self.vpc_stack)
        
        self.redis_stack = RedisClusterStack(self.app, "TestCacheStack",
            self.vpc_stack.vpc,
            env=self.env
        )
        self.redis_stack.add_dependency(self.langfuse_web_alb_stack)
        
        self.rds_stack = AuroraPostgresqlStack(self.app, "TestAuroraPostgreSQLStack",
            self.vpc_stack.vpc,
            env=self.env
        )
        self.rds_stack.add_dependency(self.redis_stack)
        
        self.s3_buckets = S3BucketStack(self.app, "TestS3BucketStack", env=self.env)
        self.s3_buckets.add_dependency(self.rds_stack)
        
        self.service_discovery_stack = ServiceDiscoveryStack(self.app, "TestServiceDiscoveryStack",
            self.vpc_stack.vpc,
            env=self.env)
        self.service_discovery_stack.add_dependency(self.s3_buckets)
        
        self.ecs_cluster_stack = ECSClusterStack(self.app, "TestECSClusterStack",
            self.vpc_stack.vpc,
            env=self.env
        )
        self.ecs_cluster_stack.add_dependency(self.service_discovery_stack)
        
        self.clickhouse_efs_stack = EFSStack(self.app, "TestClickhouseEFSStack",
            self.vpc_stack.vpc,
            env=self.env
        )
        self.clickhouse_efs_stack.add_dependency(self.ecs_cluster_stack)
        
        self.clickhouse_stack = ECSTaskClickhouseStack(self.app, "TestClickhouseECSTaskStack",
            self.ecr_stack.repositories,
            self.clickhouse_efs_stack.efs_file_system,
            env=self.env
        )
        self.clickhouse_stack.add_dependency(self.clickhouse_efs_stack)
        
        self.clickhouse_service_stack = ECSFargateServiceClickhouseStack(self.app, "TestClickhouseECSServiceStack",
            self.vpc_stack.vpc,
            self.ecs_cluster_stack.ecs_cluster,
            self.clickhouse_stack.ecs_task_definition,
            self.clickhouse_efs_stack.sg_efs_inbound,
            self.service_discovery_stack.service,
            env=self.env
        )
        self.clickhouse_service_stack.add_dependency(self.clickhouse_stack)
        
        self.langfuse_worker_stack = ECSTaskLangfuseWorkerStack(self.app, "TestWorkerECSTaskStack",
            ecr_repositories=self.ecr_stack.repositories,
            database_secret=self.rds_stack.database_secret,
            clickhouse_secret=self.clickhouse_stack.clickhouse_secret,
            clickhouse_migration_url=self.clickhouse_service_stack.clickhouse_migration_url,
            clickhouse_url=self.clickhouse_service_stack.clickhouse_url,
            redis_cluster=self.redis_stack.redis_cluster,
            s3_blob_bucket=self.s3_buckets.blob_bucket,
            s3_event_bucket=self.s3_buckets.event_bucket,
            env=self.env
        )
        self.langfuse_worker_stack.add_dependency(self.clickhouse_service_stack)
        
        self.langfuse_worker_service_stack = ECSFargateServiceLangfuseWorkerStack(self.app, "TestWorkerECSServiceStack",
            vpc=self.vpc_stack.vpc,
            ecs_cluster=self.ecs_cluster_stack.ecs_cluster,
            ecs_task_definition=self.langfuse_worker_stack.ecs_task_definition,
            sg_redis_client=self.redis_stack.sg_elasticache_client,
            sg_rds_client=self.rds_stack.sg_rds_client,
            sg_clickhouse_client=self.clickhouse_service_stack.sg_clickhouse_client,
            env=self.env
        )
        self.langfuse_worker_service_stack.add_dependency(self.langfuse_worker_stack)
        
        self.langfuse_web_stack = ECSTaskLangfuseWebStack(self.app, "TestWebECSTaskStack",
            ecr_repositories=self.ecr_stack.repositories,
            database_secret=self.rds_stack.database_secret,
            clickhouse_secret=self.clickhouse_stack.clickhouse_secret,
            clickhouse_migration_url=self.clickhouse_service_stack.clickhouse_migration_url,
            clickhouse_url=self.clickhouse_service_stack.clickhouse_url,
            redis_cluster=self.redis_stack.redis_cluster,
            s3_blob_bucket=self.s3_buckets.blob_bucket,
            s3_event_bucket=self.s3_buckets.event_bucket,
            load_balancer_url=self.langfuse_web_alb_stack.load_balancer_url,
            env=self.env
        )
        self.langfuse_web_stack.add_dependency(self.langfuse_worker_service_stack)
        
        self.langfuse_web_service_stack = ECSFargateServiceLangfuseWebStack(self.app, "TestWebECSServiceStack",
            vpc=self.vpc_stack.vpc,
            ecs_cluster=self.ecs_cluster_stack.ecs_cluster,
            ecs_task_definition=self.langfuse_web_stack.ecs_task_definition,
            sg_redis_client=self.redis_stack.sg_elasticache_client,
            sg_rds_client=self.rds_stack.sg_rds_client,
            sg_clickhouse_client=self.clickhouse_service_stack.sg_clickhouse_client,
            alb_listener=self.langfuse_web_alb_stack.alb_listener,
            env=self.env
        )
        self.langfuse_web_service_stack.add_dependency(self.langfuse_web_stack)
        
        # Create the template directly from the ALB stack
        self.clickhouse_service_template = Template.from_stack(self.clickhouse_service_stack)


# Create a single instance of the test environment to be reused by all tests
@pytest.fixture(scope="module")
def app_env():
    """Create the test application with all stacks"""
    return LangfuseAppTestEnvironment()


@pytest.fixture
def template(app_env):
    # Print the template for debugging
    template_dict = app_env.clickhouse_service_template.to_json()

    # Print all resource types in the template
    print("\n=== RESOURCE TYPES IN TEMPLATE ===")
    resource_types = set(resource["Type"] for resource in template_dict.get("Resources", {}).values())
    for rt in sorted(resource_types):
        print(f"- {rt}")
    
    # Print Service Discovery resources
    print("\n=== SERVICE DISCOVERY RESOURCES ===")
    for resource_id, resource in template_dict.get("Resources", {}).items():
        if resource.get("Type") == "AWS::ServiceDiscovery::Service":
            print(f"\nService Discovery Service: {resource_id}")
            print(json.dumps(resource, indent=2))
    
    # Print Security Group resources
    print("\n=== SECURITY GROUP RESOURCES ===")
    for resource_id, resource in template_dict.get("Resources", {}).items():
        if resource.get("Type") == "AWS::EC2::SecurityGroup":
            print(f"\nSecurity Group: {resource_id}")
            print(json.dumps(resource, indent=2))
            
            # Specifically check for ingress rules
            ingress_rules = resource.get("Properties", {}).get("SecurityGroupIngress", [])
            print(f"\nIngress Rules for {resource_id}:")
            print(json.dumps(ingress_rules, indent=2))
    
    # Print ECS Service resources
    print("\n=== ECS SERVICE RESOURCES ===")
    for resource_id, resource in template_dict.get("Resources", {}).items():
        if resource.get("Type") == "AWS::ECS::Service":
            print(f"\nECS Service: {resource_id}")
            print(json.dumps(resource, indent=2))
            
            # Specifically check for tags
            tags = resource.get("Properties", {}).get("Tags", [])
            print(f"\nTags for {resource_id}:")
            print(json.dumps(tags, indent=2))
    
    # Print all outputs
    print("\n=== OUTPUTS ===")
    for output_id, output in template_dict.get("Outputs", {}).items():
        print(f"\nOutput: {output_id}")
        print(json.dumps(output, indent=2))

    return app_env.clickhouse_service_template

def test_security_groups_created(template):
    template.resource_count_is("AWS::EC2::SecurityGroup", 2)

def test_fargate_service_created(template):
    template.has_resource_properties("AWS::ECS::Service", {
        "LaunchType": "FARGATE",
        "DesiredCount": 1,
        "ServiceName": "clickhouse"
    })

def test_cloud_map_service_association(template):
    # Instead of looking for a Service Discovery Service, check that the ECS Service has ServiceRegistries
    template.has_resource_properties("AWS::ECS::Service", {
        "ServiceRegistries": Match.array_with([
            Match.object_like({
                "RegistryArn": Match.any_value()
            })
        ])
    })

def test_security_group_ingress_rules(template):
    # The ingress rules might be created as separate AWS::EC2::SecurityGroupIngress resources
    template_dict = template.to_json()
    
    # Find all SecurityGroupIngress resources
    ingress_rules = []
    for resource_id, resource in template_dict.get("Resources", {}).items():
        if resource.get("Type") == "AWS::EC2::SecurityGroupIngress":
            ingress_rules.append(resource.get("Properties", {}))
    
    # Check that there are ingress rules for ports 8123 and 9000
    port_8123_found = False
    port_9000_found = False
    
    for rule in ingress_rules:
        if rule.get("FromPort") == 8123 and rule.get("ToPort") == 8123:
            port_8123_found = True
        if rule.get("FromPort") == 9000 and rule.get("ToPort") == 9000:
            port_9000_found = True
    
    assert port_8123_found, "No ingress rule found for port 8123"
    assert port_9000_found, "No ingress rule found for port 9000"


def test_outputs_created(template):
    # Check that the outputs exist
    template.has_output("ClickhouseUrl", {})
    template.has_output("ClickhouseMigrationUrl", {})
    
    # Get the template as a dictionary to check the structure
    template_dict = template.to_json()
    
    # Check that ClickhouseUrl uses Fn::Join and includes http:// and :8123
    clickhouse_url = template_dict.get("Outputs", {}).get("ClickhouseUrl", {}).get("Value", {})
    assert isinstance(clickhouse_url, dict), "ClickhouseUrl value should be a CloudFormation function"
    assert "Fn::Join" in clickhouse_url, "ClickhouseUrl should use Fn::Join"
    join_parts = clickhouse_url.get("Fn::Join")[1]
    assert "http://" in str(join_parts), "ClickhouseUrl should include http://"
    assert ":8123" in str(join_parts), "ClickhouseUrl should include port 8123"
    
    # Check that ClickhouseMigrationUrl uses Fn::Join and includes clickhouse:// and :9000
    migration_url = template_dict.get("Outputs", {}).get("ClickhouseMigrationUrl", {}).get("Value", {})
    assert isinstance(migration_url, dict), "ClickhouseMigrationUrl value should be a CloudFormation function"
    assert "Fn::Join" in migration_url, "ClickhouseMigrationUrl should use Fn::Join"
    join_parts = migration_url.get("Fn::Join")[1]
    assert "clickhouse://" in str(join_parts), "ClickhouseMigrationUrl should include clickhouse://"
    assert ":9000" in str(join_parts), "ClickhouseMigrationUrl should include port 9000"

    
def test_tags_added(template):
    template.has_resource_properties("AWS::ECS::Service", {
        "Tags": [{
            "Key": "Name",
            "Value": "langfuse_clickhouse"
        }]
    })