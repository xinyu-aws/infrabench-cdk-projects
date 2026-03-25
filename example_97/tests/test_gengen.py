import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from gengen import GenGen

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def vpc(stack):
    return cdk.aws_ec2.Vpc(stack, "TestVPC")

@pytest.fixture
def template(stack, vpc):
    GenGen(stack, "TestGenGen", vpc=vpc, url="https://example.com", tps=5)
    return Template.from_stack(stack)

def test_ecs_cluster_created(template):
    template.resource_count_is("AWS::ECS::Cluster", 1)

def test_fargate_task_definition_created(template):
    template.resource_count_is("AWS::ECS::TaskDefinition", 1)
    template.has_resource_properties("AWS::ECS::TaskDefinition", {
        "RequiresCompatibilities": ["FARGATE"],
        "ContainerDefinitions": Match.array_with([
            Match.object_like({
                "Image": Match.any_value(),
                "Environment": Match.array_with([
                    {
                        "Name": "URL",
                        "Value": "https://example.com"
                    }
                ])
            })
        ])
    })

def test_fargate_service_created(template):
    template.resource_count_is("AWS::ECS::Service", 1)
    template.has_resource_properties("AWS::ECS::Service", {
        "LaunchType": "FARGATE",
        "DesiredCount": 5
    })

def test_container_image_from_asset(template):
    template.has_resource_properties("AWS::ECS::TaskDefinition", {
        "ContainerDefinitions": Match.array_with([
            Match.object_like({
                "Image": {
                    "Fn::Sub": Match.string_like_regexp(".*container-assets.*")
                },
                "Name": "Pinger"
            })
        ])
    })

def test_fargate_service_no_public_ip(template):
    template.has_resource_properties("AWS::ECS::Service", {
        "NetworkConfiguration": {
            "AwsvpcConfiguration": {
                "AssignPublicIp": "DISABLED"
            }
        }
    })