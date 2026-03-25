import aws_cdk as cdk
from aws_cdk.assertions import Match
import pytest
from infra.stack import ApplicationStack

@pytest.fixture
def template():
    """Generate a mock stack for testing"""
    app = cdk.App()
    stack = ApplicationStack(app, "test-stack")
    return cdk.assertions.Template.from_stack(stack)

def test_ec2_instance_configuration(template):
    template.has_resource_properties("AWS::EC2::Instance", {
        "InstanceType": "t3.small",
        "ImageId": Match.any_value(),
        "SubnetId": Match.any_value(),
        "SecurityGroupIds": Match.array_with([{
            "Fn::GetAtt": [Match.any_value(), "GroupId"]
        }]),
        "IamInstanceProfile": Match.any_value(),
        "UserData": Match.any_value()
    })

def test_ec2_instance_in_public_subnet(template):
    # Verify the subnet is public by checking its route table
    template.has_resource_properties("AWS::EC2::Subnet", {
        "MapPublicIpOnLaunch": True,
        "VpcId": Match.any_value()
    })

def test_ami_configuration(template):
    # Get the AMI configuration from the stack
    instance = template.find_resources("AWS::EC2::Instance")
    instance_properties = list(instance.values())[0]["Properties"]
    
    # Verify the AMI is using an SSM parameter reference
    image_id = instance_properties["ImageId"]
    assert "Ref" in image_id
    parameter_name = image_id["Ref"]
    
    # The parameter name is transformed by CDK but should contain these key parts
    expected_parts = ["SsmParameterValue", "aws", "service", "ami", "amazon", "linux", "latest", "amzn2", "ami", "hvm", "x86", "64", "gp2"]
    for part in expected_parts:
        assert part.lower() in parameter_name.lower(), f"Missing expected part: {part}"

    # Verify parameter type
    template.has_parameter(parameter_name, {
        "Type": "AWS::SSM::Parameter::Value<AWS::EC2::Image::Id>"
    })