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

def test_network_security_policy_created(template):
    template.resource_count_is("AWS::OpenSearchServerless::SecurityPolicy", 2)
    
    # Check for a network security policy with the correct name and type
    template.has_resource_properties("AWS::OpenSearchServerless::SecurityPolicy", {
        "Name": Match.string_like_regexp(r"ddb-to-aoss-\d+-col-net-pol"),
        "Type": "network"
    })
    
    # Check that the policy string contains the expected elements
    template_dict = template.to_json()
    network_policy_found = False
    for resource in template_dict.get("Resources", {}).values():
        if (resource.get("Type") == "AWS::OpenSearchServerless::SecurityPolicy" and
            resource.get("Properties", {}).get("Type") == "network"):
            
            policy_str = resource.get("Properties", {}).get("Policy", "")
            assert "AllowFromPublic" in policy_str and "true" in policy_str.lower(), "Policy should include AllowFromPublic: true"
            assert "ResourceType" in policy_str and "dashboard" in policy_str, "Policy should include ResourceType: dashboard"
            assert "Resource" in policy_str and "collection/ddb-to-aoss" in policy_str, "Policy should include Resource with collection name"
            
            network_policy_found = True
            break
    
    assert network_policy_found, "Network security policy not found"

def test_encryption_security_policy_created(template):
    # Check for an encryption security policy with the correct name and type
    template.has_resource_properties("AWS::OpenSearchServerless::SecurityPolicy", {
        "Name": Match.string_like_regexp(r"ddb-to-aoss-\d+-col-encr-pol"),
        "Type": "encryption"
    })
    
    # Check that the policy string contains the expected elements
    template_dict = template.to_json()
    encryption_policy_found = False
    for resource in template_dict.get("Resources", {}).values():
        if (resource.get("Type") == "AWS::OpenSearchServerless::SecurityPolicy" and
            resource.get("Properties", {}).get("Type") == "encryption"):
            
            policy_str = resource.get("Properties", {}).get("Policy", "")
            assert "AWSOwnedKey" in policy_str and "true" in policy_str.lower(), "Policy should include AWSOwnedKey: true"
            assert "ResourceType" in policy_str and "collection" in policy_str, "Policy should include ResourceType: collection"
            assert "Resource" in policy_str and "collection/ddb-to-aoss" in policy_str, "Policy should include Resource with collection name"
            
            encryption_policy_found = True
            break
    
    assert encryption_policy_found, "Encryption security policy not found"

