import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from frontend_fargate_construct import FrontendFargateConstruct

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack", env=cdk.Environment(region="us-west-2"))

class DummyApiAuthConstruct:
    class Domain:
        def __init__(self, domain_name="test-domain"):
            self.domain_name = domain_name

    class Client:
        def __init__(self, client_id="test-client-id"):
            self.user_pool_client_id = client_id

    class Api:
        def __init__(self, graphql_url="https://test-api.appsync-api.region.amazonaws.com/graphql"):
            self.graphql_url = graphql_url

    def __init__(self, 
                 domain_name="test-domain", 
                 client_id="test-client-id",
                 graphql_url="https://test-api.appsync-api.region.amazonaws.com/graphql"):
        self.domain = self.Domain(domain_name)
        self.client = self.Client(client_id)
        self.api = self.Api(graphql_url)

@pytest.fixture
def template(stack):
    construct = FrontendFargateConstruct(
        stack,
        "TestFrontendFargate",
        api_auth_construct=DummyApiAuthConstruct()
    )
    return Template.from_stack(stack)

def test_fargate_task_definition_creation(template):
    template.has_resource_properties("AWS::ECS::TaskDefinition", {
        "NetworkMode": "awsvpc",
        "RequiresCompatibilities": ["FARGATE"],
        "Cpu": "1024",
        "Memory": "2048"
    })

def test_task_role_name(template):
    template.has_resource_properties("AWS::IAM::Role", {
        "RoleName": Match.string_like_regexp(f"ECSTaskRole-TestFrontendFargate*")
    })

def test_task_definition_role_reference(template):
    # First, find the role's logical ID
    role_logical_id = None
    template_json = template.to_json()
    for logical_id, resource in template_json['Resources'].items():
        if (resource['Type'] == 'AWS::IAM::Role' and 
            'ECSTaskRole' in resource['Properties'].get('RoleName', '')):
            role_logical_id = logical_id
            break
    
    # Then verify the task definition references this role
    template.has_resource_properties("AWS::ECS::TaskDefinition", {
        "TaskRoleArn": {
            "Fn::GetAtt": [role_logical_id, "Arn"]
        }
    })

