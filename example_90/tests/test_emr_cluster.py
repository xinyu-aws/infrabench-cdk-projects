import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from emr_pattern.emr_pattern_stack import EmrPatternStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return EmrPatternStack(app, "TestStack", ssh_origin_ip=None)

@pytest.fixture
def template(stack):
    template_obj = Template.from_stack(stack)
    
    return template_obj


def test_emr_cluster_properties(template):
    # Test EMR cluster basic properties
    template.has_resource_properties("AWS::EMR::Cluster", {
        "Name": "emr_cluster_cdk_pattern",
        "ReleaseLabel": "emr-6.8.0",
        "Applications": Match.array_with([
            {"Name": "Spark"}
        ])
    })

def test_emr_instance_groups(template):
    # Test master and core instance groups
    template.has_resource_properties("AWS::EMR::Cluster", {
        "Instances": {
            "MasterInstanceGroup": {
                "InstanceCount": 1,
                "InstanceType": "m6g.xlarge",
                "Market": "ON_DEMAND"
            },
            "CoreInstanceGroup": {
                "InstanceCount": 2,
                "InstanceType": "m6g.xlarge",
                "Market": "ON_DEMAND"
            }
        }
    })

def test_emr_vpc_and_subnet(template):
    # Test VPC and subnet configuration
    template.has_resource_properties("AWS::EMR::Cluster", {
        "Instances": {
            "Ec2SubnetId": Match.any_value()
        }
    })

def test_emr_ssh_key(template):
    # Test EC2 key pair configuration
    template.has_resource_properties("AWS::EMR::Cluster", {
        "Instances": {
            "Ec2KeyName": "emr_test"
        }
    })

def test_emr_auto_termination(template):
    # Get the template as a dictionary
    template_dict = template.to_json()
    
    # Find the EMR cluster
    for resource in template_dict.get("Resources", {}).values():
        if resource.get("Type") == "AWS::EMR::Cluster":
            # Check if AutoTerminationPolicy exists
            auto_termination = resource.get("Properties", {}).get("AutoTerminationPolicy", {})
            
            # If it's empty, the test should fail
            assert "IdleTimeout" in auto_termination, "AutoTerminationPolicy should have IdleTimeout set"
            assert auto_termination["IdleTimeout"] == 60*60, f"IdleTimeout should be 3600, got {auto_termination.get('IdleTimeout')}"
            return
    
    assert False, "EMR cluster not found"

def test_emr_logging(template):
    # Get the template as a dictionary
    template_dict = template.to_json()
    
    # Find the EMR cluster
    for resource in template_dict.get("Resources", {}).values():
        if resource.get("Type") == "AWS::EMR::Cluster":
            # Get the LogUri
            log_uri = resource.get("Properties", {}).get("LogUri", {})
            
            # Check if it's a string or a CloudFormation function
            if isinstance(log_uri, str):
                assert "s3://" in log_uri and "elasticmapreduce_logs/" in log_uri, "LogUri should contain s3:// and elasticmapreduce_logs/"
            elif isinstance(log_uri, dict) and "Fn::Join" in log_uri:
                # Check the parts of the Fn::Join
                join_parts = log_uri["Fn::Join"][1]
                join_str = "".join([str(part) for part in join_parts if isinstance(part, str)])
                assert "s3://" in join_str and "elasticmapreduce_logs/" in join_str, "LogUri should contain s3:// and elasticmapreduce_logs/"
            else:
                assert False, f"LogUri has unexpected format: {log_uri}"
            return
    
    assert False, "EMR cluster not found"


def test_emr_security_configuration(template):
    # Get the template as a dictionary
    template_dict = template.to_json()
    
    # Find the EMR cluster
    for resource in template_dict.get("Resources", {}).values():
        if resource.get("Type") == "AWS::EMR::Cluster":
            # Check if SecurityConfiguration exists and is not empty
            security_config = resource.get("Properties", {}).get("SecurityConfiguration")
            assert security_config is not None and security_config != "", "SecurityConfiguration should be set"
            return
    
    assert False, "EMR cluster not found"


def test_emr_iam_roles(template):
    # Test IAM roles configuration
    template.has_resource_properties("AWS::EMR::Cluster", {
        "JobFlowRole": Match.any_value(),
        "ServiceRole": Match.any_value()
    })

def test_emr_master_security_group(template):
    # Get the template as a dictionary
    template_dict = template.to_json()
    
    # Find the EMR cluster
    for resource in template_dict.get("Resources", {}).values():
        if resource.get("Type") == "AWS::EMR::Cluster":
            # Check if AdditionalMasterSecurityGroups exists and is not empty
            instances = resource.get("Properties", {}).get("Instances", {})
            additional_sg = instances.get("AdditionalMasterSecurityGroups", [])
            
            assert len(additional_sg) > 0, "AdditionalMasterSecurityGroups should not be empty"
            return
    
    assert False, "EMR cluster not found"

