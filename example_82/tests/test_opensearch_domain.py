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


def test_opensearch_domain_created(template):
    template.resource_count_is("AWS::OpenSearchService::Domain", 1)

def test_opensearch_version(template):
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "EngineVersion": Match.string_like_regexp("OpenSearch_1.3")
    })

def test_domain_name(template):
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "DomainName": "opensearch-stack-demo"
    })

def test_data_node_config(template):
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "ClusterConfig": Match.object_like({
            "InstanceType": "m6g.large.search",
            "InstanceCount": 2
        })
    })

def test_master_node_config(template):
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "ClusterConfig": Match.object_like({
            "DedicatedMasterEnabled": False
            # Remove DedicatedMasterType and DedicatedMasterCount since they're not present when DedicatedMasterEnabled is False
        })
    })


def test_warm_node_config(template):
    # Since warm nodes are not configured in your domain, we should check that WarmEnabled is not present
    # or is explicitly set to false
    template_dict = template.to_json()
    for resource in template_dict.get("Resources", {}).values():
        if resource.get("Type") == "AWS::OpenSearchService::Domain":
            cluster_config = resource.get("Properties", {}).get("ClusterConfig", {})
            # Check that WarmEnabled is either not present or explicitly set to false
            assert "WarmEnabled" not in cluster_config or cluster_config.get("WarmEnabled") is False, \
                "WarmEnabled should not be present or should be false"
            # Check that WarmType and WarmCount are not present
            assert "WarmType" not in cluster_config, "WarmType should not be present"
            assert "WarmCount" not in cluster_config, "WarmCount should not be present"
            return

def test_ebs_config(template):
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "EBSOptions": Match.object_like({
            "EBSEnabled": True,
            "VolumeType": "gp3",
            "VolumeSize": 100
        })
    })

def test_vpc_config(template):
    # More specific test based on the actual VPC configuration
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "VPCOptions": {
            "SubnetIds": Match.array_with([
                Match.object_like({"Ref": Match.string_like_regexp(".*PrivateSubnet1.*")}),
                Match.object_like({"Ref": Match.string_like_regexp(".*PrivateSubnet2.*")})
            ]),
            "SecurityGroupIds": Match.array_with([
                Match.object_like({"Fn::GetAtt": Match.array_with([
                    Match.string_like_regexp(".*SecGrp.*"),
                    "GroupId"
                ])})
            ])
        }
    })

def test_zone_awareness_config(template):
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "ClusterConfig": Match.object_like({
            "ZoneAwarenessEnabled": True,
            "ZoneAwarenessConfig": {
                "AvailabilityZoneCount": 2
            }
            # Remove AvailabilityZoneCount at the top level since it's inside ZoneAwarenessConfig
        })
    })

def test_encryption_config(template):
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "DomainEndpointOptions": {"EnforceHTTPS": True},
        "NodeToNodeEncryptionOptions": {"Enabled": True},
        "EncryptionAtRestOptions": {"Enabled": True}
    })

def test_access_control_config(template):
    template.has_resource_properties("AWS::OpenSearchService::Domain", {
        "AdvancedSecurityOptions": {
            "Enabled": True,
            "InternalUserDatabaseEnabled": True,
            "MasterUserOptions": Match.object_like({
                "MasterUserName": 'opensearch',
                "MasterUserPassword": Match.any_value()
            })
        }
    })

def test_removal_policy(template):
    template_dict = template.to_json()
    for resource_id, resource in template_dict.get("Resources", {}).items():
        if resource.get("Type") == "AWS::OpenSearchService::Domain":
            assert resource.get("DeletionPolicy") == "Delete", "OpenSearch domain should have DeletionPolicy: Delete"
            return
    assert False, "OpenSearch domain not found"