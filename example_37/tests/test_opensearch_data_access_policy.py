import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from ddb_zero_etl.ddb_to_aoss_zero_etl_stack import DdbToAossZeroEtlStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return DdbToAossZeroEtlStack(app, "TestStack")

@pytest.fixture
def template(stack):
    template_obj = Template.from_stack(stack)
    return template_obj


def test_data_access_policy_created(template):
    template.has_resource_properties("AWS::OpenSearchServerless::AccessPolicy", {
        "Name": Match.string_like_regexp(r"ddb-to-aoss-\d+-col-data-pol"),
        "Description": "Policy for data access",
        "Type": "data"
    })

def test_data_access_policy_content(template):
    # First check the basic properties
    template.has_resource_properties("AWS::OpenSearchServerless::AccessPolicy", {
        "Type": "data",
        "Name": Match.string_like_regexp(r"ddb-to-aoss-\d+-col-data-pol")
    })
    
    # Then check that the Policy property exists and is a Fn::Join
    template_dict = template.to_json()
    for resource in template_dict.get("Resources", {}).values():
        if (resource.get("Type") == "AWS::OpenSearchServerless::AccessPolicy" and
            resource.get("Properties", {}).get("Type") == "data"):
            
            policy = resource.get("Properties", {}).get("Policy", {})
            assert isinstance(policy, dict) and "Fn::Join" in policy, "Policy should be a Fn::Join"
            
            # Convert the joined parts to a single string for easier checking
            join_parts = policy["Fn::Join"][1]
            policy_str = "".join([str(part) for part in join_parts])
            
            # Check for key elements in the policy string
            assert "collection/ddb-to-aoss" in policy_str, "Policy should include collection resource"
            assert "index/ddb-to-aoss" in policy_str, "Policy should include index resource"
            assert "aoss:CreateCollectionItems" in policy_str, "Policy should include collection permissions"
            assert "aoss:ReadDocument" in policy_str, "Policy should include document permissions"
            assert "data-access-rule" in policy_str, "Policy should include description"
            
            # Check for the role ARN reference
            role_ref_found = False
            for part in join_parts:
                if isinstance(part, dict) and "Fn::GetAtt" in part:
                    attr_parts = part["Fn::GetAtt"]
                    if "Role" in attr_parts[0] and attr_parts[1] == "Arn":
                        role_ref_found = True
                        break
            
            assert role_ref_found, "Policy should include role ARN reference"
            return
    
    assert False, "Access policy with required properties not found"


def test_data_access_policy_dependencies(template):
    template.has_resource("AWS::OpenSearchServerless::AccessPolicy", {
        "DependsOn": Match.array_with([
            Match.string_like_regexp(r".*Collection.*"),
            Match.string_like_regexp(r".*Pipeline.*")
        ])
    })
