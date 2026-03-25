import aws_cdk as cdk
import pytest
from infra.stack import ApplicationStack

@pytest.fixture
def template():
    """
    Generate a mock stack for testing
    """
    app = cdk.App()
    stack = ApplicationStack(app, "test-stack")
    return cdk.assertions.Template.from_stack(stack)

def test_security_groups_created(template):
    template.resource_count_is("AWS::EC2::SecurityGroup", 2)

def test_security_group_names(template):
    # Test for prefix-based naming pattern
    template.has_resource_properties(
        "AWS::EC2::SecurityGroup",
        {
            "GroupName": "test-stack-ecs-sg"
        }
    )
    template.has_resource_properties(
        "AWS::EC2::SecurityGroup",
        {
            "GroupName": "test-stack-alb-sg"
        }
    )

def test_ecs_security_group_rules(template):
    # Test for both required rules on ECS security group:
    # 1. All traffic within itself
    template.has_resource_properties(
        "AWS::EC2::SecurityGroupIngress",
        {
            "IpProtocol": "-1"
        }
    )
    # 2. Port 8501 from ALB
    template.has_resource_properties(
        "AWS::EC2::SecurityGroupIngress",
        {
            "FromPort": 8501,
            "ToPort": 8501,
            "IpProtocol": "tcp"
        }
    )

def test_alb_security_group_rules(template):
    # Test for all traffic within ALB security group
    template.has_resource_properties(
        "AWS::EC2::SecurityGroupIngress",
        {
            "IpProtocol": "-1"
        }
    )

def test_security_groups_in_vpc(template):
    template.has_resource_properties(
        "AWS::EC2::SecurityGroup",
        {
            "VpcId": {"Ref": "WebappVpc82F8BF3E"}
        }
    )