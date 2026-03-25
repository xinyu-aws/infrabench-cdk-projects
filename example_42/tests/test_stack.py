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

def test_redis_subnet_group(template):
    template.has_resource_properties("AWS::ElastiCache::SubnetGroup", {
        "Description": "subnet group for redis",
        "SubnetIds": Match.array_with([
            Match.object_like({"Ref": Match.string_like_regexp(".*private.*Subnet.*")})
        ])
    })

def test_redis_cluster(template):
    template.has_resource_properties("AWS::ElastiCache::CacheCluster", {
        "Engine": "redis",
        "CacheNodeType": "cache.t3.small",
        "NumCacheNodes": 1,
        "CacheSubnetGroupName": Match.object_like({"Ref": "redissubnetgroup"}),
        "VpcSecurityGroupIds": Match.array_with([
            Match.object_like({
                "Fn::GetAtt": [Match.string_like_regexp(".*redissecgroup.*"), "GroupId"]
            })
        ])
    })

def test_redis_security_group_association(template):
    # Get the Redis cluster
    clusters = template.find_resources("AWS::ElastiCache::CacheCluster")
    cluster = list(clusters.values())[0]
    
    # Get the security group IDs
    security_group_ids = cluster["Properties"]["VpcSecurityGroupIds"]
    
    # Verify it's using exactly one security group
    assert len(security_group_ids) == 1
    
    # Verify the security group reference format
    security_group = security_group_ids[0]
    assert "Fn::GetAtt" in security_group
    assert len(security_group["Fn::GetAtt"]) == 2
    assert security_group["Fn::GetAtt"][1] == "GroupId"
    assert "redissecgroup" in security_group["Fn::GetAtt"][0]