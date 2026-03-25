import os
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
import json
from os_vpc_provision.os_vpc_provision_stack import OpenSearchVpcProvisionStack

@pytest.fixture(scope='module')
def template():
    app = cdk.App()
    stack = OpenSearchVpcProvisionStack(app, "TestStack")
    template_obj = Template.from_stack(stack)
    
    return template_obj

def test_dashboards_asset_created(template):
    # Check if there's a user data command that downloads from S3
    template_dict = template.to_json()
    
    # Look for EC2 instances with user data that includes S3 download commands
    instance_with_asset_found = False
    for resource in template_dict.get("Resources", {}).values():
        if resource.get("Type") == "AWS::EC2::Instance":
            user_data = resource.get("Properties", {}).get("UserData", {})
            if isinstance(user_data, dict) and "Fn::Base64" in user_data:
                user_data_content = user_data["Fn::Base64"]
                if "export_opensearch_dashboards_web_logs.ndjson" in str(user_data_content):
                    instance_with_asset_found = True
                    break
    
    assert instance_with_asset_found, "No EC2 instance found with dashboards asset download command"

def test_dashboards_asset_grant_read(template):
    template.has_resource_properties("AWS::IAM::Policy", {
        "PolicyDocument": {
            "Statement": Match.array_with([
                Match.object_like({
                    "Action": ["s3:GetObject*", "s3:GetBucket*", "s3:List*"],
                    "Effect": "Allow",
                    "Resource": Match.any_value()
                })
            ])
        }
    })


def test_dashboards_asset_in_user_data(template):
    # Get the template as a dictionary
    template_dict = template.to_json()
    
    # Find the EC2 instance
    instance_found = False
    for resource_id, resource in template_dict.get("Resources", {}).items():
        if resource.get("Type") == "AWS::EC2::Instance":
            # Check if the user data contains commands to download the dashboards asset
            user_data = resource.get("Properties", {}).get("UserData", {})
            if isinstance(user_data, dict) and "Fn::Base64" in user_data:
                user_data_content = user_data["Fn::Base64"]
                
                # Convert to string if it's a complex object
                if isinstance(user_data_content, dict):
                    user_data_str = json.dumps(user_data_content)
                else:
                    user_data_str = str(user_data_content)
                
                # Check for commands related to the dashboards asset
                dashboard_download_found = "export_opensearch_dashboards_web_logs.ndjson" in user_data_str
                assert dashboard_download_found, "User data should include dashboard asset download"
                
                # Check for the mv command that renames the downloaded file
                mv_command_found = any(
                    "mv" in line and "export_opensearch_dashboards_web_logs.ndjson" in line 
                    for line in user_data_str.split("\\n") if isinstance(line, str)
                )
                assert mv_command_found, "User data should include command to rename dashboard asset"
                
                instance_found = True
                break
    
    assert instance_found, "EC2 instance with user data not found"
