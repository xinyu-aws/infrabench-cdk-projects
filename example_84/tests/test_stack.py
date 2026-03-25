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

def test_db_security_group(template):
    # Test the main security group
    template.has_resource_properties("AWS::EC2::SecurityGroup", {
        "GroupName": "db-sec-group",
        "SecurityGroupEgress": [
            {
                "CidrIp": "0.0.0.0/0",
                "IpProtocol": "-1"
            }
        ],
        "VpcId": Match.any_value()
    })

    # Test the ingress rule
    template.has_resource_properties("AWS::EC2::SecurityGroupIngress", {
        "FromPort": 3306,
        "ToPort": 3306,
        "IpProtocol": "tcp",
        "GroupId": Match.object_like({
            "Fn::GetAtt": [Match.string_like_regexp(".*dbsecgroup.*"), "GroupId"]
        }),
        "SourceSecurityGroupId": Match.object_like({
            "Fn::GetAtt": [Match.string_like_regexp(".*webserver.*"), "GroupId"]
        })
    })
def test_rds_instance(template):
    template.has_resource_properties("AWS::RDS::DBInstance", {
        "DBName": "covid",
        "Engine": "mysql",
        "EngineVersion": "8.0.28",
        "DBInstanceClass": "db.t3.medium",
        "StorageEncrypted": True,
        "DeletionProtection": False,
        "EnableIAMDatabaseAuthentication": True,
        "Port": "3306",  # Note: Port is a string in the template
        "PubliclyAccessible": False,
        "VPCSecurityGroups": Match.array_with([
            Match.object_like({
                "Fn::GetAtt": [Match.string_like_regexp(".*dbsecgroup.*"), "GroupId"]
            })
        ])
    })

def test_rds_subnet_placement(template):
    # Verify RDS instance has a subnet group in private subnets
    template.has_resource_properties("AWS::RDS::DBSubnetGroup", {
        "DBSubnetGroupDescription": Match.string_like_regexp(".*Subnet group for.*"),
        "SubnetIds": Match.array_with([
            Match.object_like({"Ref": Match.string_like_regexp(".*private.*")}),
            Match.object_like({"Ref": Match.string_like_regexp(".*private.*")})
        ])
    })