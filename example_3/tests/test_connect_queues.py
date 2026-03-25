import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
import json
from stack import ConnectQueues

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def template(stack):
    construct = ConnectQueues(stack, "TestConnectQueues")
    return Template.from_stack(stack)

def test_custom_resource_created(template):
    # Test if the custom resource is created
    template.resource_count_is("Custom::AWS", 1)

def test_custom_resource_properties(template):
    # Find the matching resource
    matches = template.find_resources("Custom::AWS")
    
    # Get the first (and presumably only) matching resource
    resource = list(matches.values())[0]
    print(resource)
    
    # Extract the Create property and parse it from JSON string to object
    create_config = json.loads(resource['Properties']['Create'])
    print(create_config)
    assert create_config['action'] == 'listQueues'
    assert create_config['service'] == 'connect'
    assert create_config['parameters'] == {
        'InstanceId': 'test-instance-id',
        'MaxResults': 1
    }
    assert create_config['outputPaths'] == ['QueueSummaryList']
    assert create_config['physicalResourceId'] == {'id': 'QueueList'}

def test_iam_policy(template):
    # Test if the IAM policy is created with the correct permissions
    template.has_resource_properties("AWS::IAM::Policy", {
        "PolicyDocument": {
            "Statement": Match.array_with([{
                "Action": "connect:ListQueues",
                "Effect": "Allow",
                "Resource": "*"
            }])
        }
    })
