import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
import importlib

# Import the stack from app.py
module = importlib.import_module('app')
EMRClusterStack = getattr(module, 'EMRClusterStack')

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    # Create the stack with required parameters
    return EMRClusterStack(
        app,
        "test-emr-cluster",
        s3_log_bucket="test-log-bucket",
        s3_script_bucket="test-script-bucket",
        spark_script="test-script.py"
    )

@pytest.fixture
def template(stack):
    return Template.from_stack(stack)

def test_emr_service_role_created(template):
    # Test that the EMR service role exists with correct service principal
    template.resource_count_is("AWS::IAM::Role", 2)
    
    # Find the service role by looking for the elasticmapreduce service principal
    template.has_resource("AWS::IAM::Role", {
        "Properties": {
            "AssumeRolePolicyDocument": {
                "Statement": [{
                    "Action": "sts:AssumeRole",
                    "Effect": "Allow",
                    "Principal": {"Service": "elasticmapreduce.amazonaws.com"}
                }]
            }
        }
    })

def test_emr_service_role_has_inline_policy(template):
    # Test that a role has the read_scripts_document inline policy
    # Use object_like to match only specific parts without requiring an exact match
    template.has_resource_properties(
        "AWS::IAM::Role",
        Match.object_like({
            "Policies": [{
                "PolicyDocument": {
                    "Statement": [{
                        "Action": "s3:GetObject",
                        "Effect": "Allow",
                        "Resource": "arn:aws:s3:::test-script-bucket/*"
                    }]
                }
            }]
        })
    )

def test_emr_job_flow_role_created(template):
    # Test that the EMR EC2 instance role exists with correct service principal
    template.has_resource("AWS::IAM::Role", {
        "Properties": {
            "AssumeRolePolicyDocument": {
                "Statement": [{
                    "Action": "sts:AssumeRole",
                    "Effect": "Allow",
                    "Principal": {"Service": "ec2.amazonaws.com"}
                }]
            }
        }
    })

def test_emr_service_role_has_emr_managed_policy(template):
    # Find the role with elasticmapreduce service and check it has the correct policy
    # Using Match.object_like to do a partial match on the role properties
    template.has_resource_properties(
        "AWS::IAM::Role", 
        Match.object_like({
            "AssumeRolePolicyDocument": {
                "Statement": [{
                    "Principal": {"Service": "elasticmapreduce.amazonaws.com"}
                }]
            }
        })
    )
    
    # Count the number of resources where the role name includes AmazonElasticMapReduceRole
    resources = template.to_json()["Resources"]
    service_role_resources = [
        r for r in resources.values() 
        if r.get("Type") == "AWS::IAM::Role" and
        "elasticmapreduce.amazonaws.com" in str(r.get("Properties", {}).get("AssumeRolePolicyDocument", {}))
    ]
    
    # Find the service role and verify it has the correct managed policy
    for resource in service_role_resources:
        managed_policy_arns = resource.get("Properties", {}).get("ManagedPolicyArns", [])
        assert any("AmazonElasticMapReduceRole" in str(arn) for arn in managed_policy_arns), \
            "EMR service role should have AmazonElasticMapReduceRole managed policy"

def test_emr_job_flow_role_has_ec2_managed_policy(template):
    # Find the role with ec2 service and check it has the correct policy
    # Using Match.object_like to do a partial match on the role properties
    template.has_resource_properties(
        "AWS::IAM::Role", 
        Match.object_like({
            "AssumeRolePolicyDocument": {
                "Statement": [{
                    "Principal": {"Service": "ec2.amazonaws.com"}
                }]
            }
        })
    )
    
    # Count the number of resources where the role name includes AmazonElasticMapReduceforEC2Role
    resources = template.to_json()["Resources"]
    job_flow_role_resources = [
        r for r in resources.values() 
        if r.get("Type") == "AWS::IAM::Role" and
        "ec2.amazonaws.com" in str(r.get("Properties", {}).get("AssumeRolePolicyDocument", {}))
    ]
    
    # Find the job flow role and verify it has the correct managed policy
    for resource in job_flow_role_resources:
        managed_policy_arns = resource.get("Properties", {}).get("ManagedPolicyArns", [])
        assert any("AmazonElasticMapReduceforEC2Role" in str(arn) for arn in managed_policy_arns), \
            "EMR job flow role should have AmazonElasticMapReduceforEC2Role managed policy"