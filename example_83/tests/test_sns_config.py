import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from os_vpc_provision.os_vpc_provision_stack import OpenSearchVpcProvisionStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return OpenSearchVpcProvisionStack(app, "TestStack")

@pytest.fixture
def template(stack):
    template_obj = Template.from_stack(stack)
    return template_obj

def test_sns_topic_created(template):
    template.resource_count_is("AWS::SNS::Topic", 1)

def test_sns_subscription_created(template):
    template.resource_count_is("AWS::SNS::Subscription", 1)

def test_sns_subscription_protocol(template):
    template.has_resource_properties("AWS::SNS::Subscription", {
        "Protocol": "email"
    })

def test_sns_policy_created(template):
    template.resource_count_is("AWS::IAM::ManagedPolicy", 1)

def test_sns_policy_actions(template):
    template.has_resource_properties("AWS::IAM::ManagedPolicy", {
        "PolicyDocument": {
            "Statement": Match.array_with([{
                "Action": "sns:publish",
                "Effect": "Allow",
                "Resource": Match.any_value()
            }])
        }
    })

def test_sns_role_created(template):
    roles = template.find_resources("AWS::IAM::Role")
    assert len(roles) >= 1, f"Expected at least one IAM role, but found {len(roles)}"

def test_sns_role_assume_policy(template):
    template.has_resource_properties("AWS::IAM::Role", {
        "AssumeRolePolicyDocument": {
            "Statement": Match.array_with([{
                "Action": "sts:AssumeRole",
                "Effect": "Allow",
                "Principal": {
                    "Service": "es.amazonaws.com"
                }
            }])
        }
    })

def test_sns_role_managed_policy(template):
    # Get the template as a dictionary
    template_dict = template.to_json()
    
    # Find the OpenSearch role
    opensearch_role = None
    for resource_id, resource in template_dict.get("Resources", {}).items():
        if resource.get("Type") == "AWS::IAM::Role":
            assume_role_doc = resource.get("Properties", {}).get("AssumeRolePolicyDocument", {})
            statements = assume_role_doc.get("Statement", [])
            
            for statement in statements:
                principal = statement.get("Principal", {})
                if (principal.get("Service") == "es.amazonaws.com" and 
                    statement.get("Action") == "sts:AssumeRole"):
                    opensearch_role = resource
                    break
            
            if opensearch_role:
                break
    
    assert opensearch_role is not None, "OpenSearch role not found"
    
    # Check that the role has a managed policy that starts with opensearchdemopolicy
    managed_policy_arns = opensearch_role.get("Properties", {}).get("ManagedPolicyArns", [])
    
    policy_found = False
    for arn in managed_policy_arns:
        if isinstance(arn, dict) and "Ref" in arn:
            policy_id = arn["Ref"]
            if policy_id.startswith("opensearchdemopolicy"):
                policy_found = True
                break
    
    assert policy_found, "No managed policy found that starts with 'opensearchdemopolicy'"


