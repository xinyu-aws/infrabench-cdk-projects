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

def test_opensearch_domain_created(template):
    # Test if the OpenSearch domain is created
    template.resource_count_is("AWS::OpenSearchService::Domain", 1)

def test_opensearch_version(template):
    # Test if the correct OpenSearch version is used
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "EngineVersion": "OpenSearch_2.3"
    })

def test_capacity_config(template):
    # Test if the capacity is configured correctly
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "ClusterConfig": {
            "InstanceCount": 3,
            "InstanceType": "t3.medium.search",
            "DedicatedMasterEnabled": True,
            "DedicatedMasterCount": 3,
            "DedicatedMasterType": "t3.small.search"
        }
    })

def test_ebs_config(template):
    # Test if EBS is configured correctly
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "EBSOptions": {
            "EBSEnabled": True,
            "VolumeSize": 10,
            "VolumeType": "gp3"
        }
    })

def test_encryption_config(template):
    # Test if encryption is enabled
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "EncryptionAtRestOptions": {"Enabled": True},
        "NodeToNodeEncryptionOptions": {"Enabled": True}
    })

def test_fine_grained_access_control(template):
    # Test if fine-grained access control is enabled
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "AdvancedSecurityOptions": {
            "Enabled": True,
            "InternalUserDatabaseEnabled": True,
            "MasterUserOptions": {
                "MasterUserName": "admin-user"
            }
        }
    })

def test_zone_awareness(template):
    # Test if zone awareness is configured correctly
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "ClusterConfig": {
            "ZoneAwarenessEnabled": True,
            "ZoneAwarenessConfig": {
                "AvailabilityZoneCount": 3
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