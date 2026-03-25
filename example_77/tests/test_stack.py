import aws_cdk as cdk
from aws_cdk.assertions import Match
import pytest
from infra.stack import ApplicationStack

@pytest.fixture
def template():
    """Generate a mock stack for testing"""
    app = cdk.App()
    stack = ApplicationStack(app, "test-stack")
    return cdk.assertions.Template.from_stack(stack)

def test_neptune_subnet_group_created(template):
    template.has_resource_properties(
        "AWS::Neptune::DBSubnetGroup",
        {
            "DBSubnetGroupDescription": Match.any_value(),  # Prompt just requires a description
            "DBSubnetGroupName": Match.string_like_regexp("test-stack.*"),  # Just verify prefix usage
            "SubnetIds": Match.array_with([
                {"Ref": Match.string_like_regexp(".*PrivateSubnet.*")},
                {"Ref": Match.string_like_regexp(".*PrivateSubnet.*")}
            ])
        }
    )

def test_neptune_cluster_created(template):
    cluster = template.find_resources("AWS::Neptune::DBCluster")
    assert len(cluster) == 1
    
    properties = list(cluster.values())[0]["Properties"]
    
    # Check required properties from prompt
    assert properties["DBClusterIdentifier"].startswith("test-stack")
    assert properties["EngineVersion"] == "1.2.1.0"
    assert properties["ServerlessScalingConfiguration"] == {
        "MinCapacity": 1.0,
        "MaxCapacity": 5.0
    }
    
    # Verify security group and role are present
    assert len(properties["VpcSecurityGroupIds"]) > 0
    assert len(properties["AssociatedRoles"]) > 0
    
    # Verify subnet group reference
    assert properties["DBSubnetGroupName"] == {
        "Ref": "NeptuneSubnetGroup"
    }

def test_neptune_cluster_uses_private_subnets(template):
    vpc_resources = template.find_resources("AWS::EC2::VPC")
    subnet_group = template.find_resources("AWS::Neptune::DBSubnetGroup")
    
    assert len(vpc_resources) == 1
    assert len(subnet_group) == 1
    
    subnet_group_props = template.find_resources("AWS::Neptune::DBSubnetGroup")["NeptuneSubnetGroup"]["Properties"]
    assert len(subnet_group_props["SubnetIds"]) == 2
    assert all("PrivateSubnet" in ref["Ref"] for ref in subnet_group_props["SubnetIds"])