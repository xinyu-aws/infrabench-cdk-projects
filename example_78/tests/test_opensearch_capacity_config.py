import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from opensearch_simple_domain.opensearch_simple_domain_stack import OpensearchSimpleDomainStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return OpensearchSimpleDomainStack(app, "TestStack")

@pytest.fixture
def template(stack):
    return Template.from_stack(stack)

def test_opensearch_capacity_config(template):
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "ClusterConfig": {
            "DedicatedMasterEnabled": True,
            "DedicatedMasterCount": 3,
            "DedicatedMasterType": "t3.small.search",
            "InstanceCount": 3,
            "InstanceType": "t3.medium.search"
        }
    })

def test_opensearch_ebs_config(template):
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "EBSOptions": {
            "EBSEnabled": True,
            "VolumeSize": 10,
            "VolumeType": "gp3"
        }
    })

def test_opensearch_version(template):
    # Test if the correct OpenSearch version is used
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "EngineVersion": "OpenSearch_2.3"
    })

def test_zone_awareness_config(template):
    # Test if zone awareness is configured correctly
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "ClusterConfig": {
            "ZoneAwarenessEnabled": True,
            "ZoneAwarenessConfig": {
                "AvailabilityZoneCount": 3
            }
        }
    })

def test_encryption_config(template):
    # Test if encryption at rest is enabled
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "EncryptionAtRestOptions": {
            "Enabled": True
        }
    })

def test_node_to_node_encryption(template):
    # Test if node-to-node encryption is enabled
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "NodeToNodeEncryptionOptions": {
            "Enabled": True
        }
    })

def test_advanced_security_options(template):
    # Test if fine-grained access control is enabled with the correct master user
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "AdvancedSecurityOptions": {
            "Enabled": True,
            "InternalUserDatabaseEnabled": True,
            "MasterUserOptions": {
                "MasterUserName": "admin-user"
            }
        }
    })

def test_enforce_https(template):
    # Test if HTTPS is enforced
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "DomainEndpointOptions": {
            "EnforceHTTPS": True
        }
    })

def test_domain_created(template):
    # Test if the OpenSearch domain is created
    template.resource_count_is("AWS::OpenSearchService::Domain", 1)

