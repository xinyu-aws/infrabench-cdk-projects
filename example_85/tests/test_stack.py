import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from infra.lambda_redshift_ddl_stack import RedshiftDdlStack

@pytest.fixture
def template():
    """Get the parent stack template"""
    app = cdk.App()
    stack = RedshiftDdlStack(app, "test-stack")
    return Template.from_stack(stack)

def test_secret_manager_configuration(template):
    """Test if Secrets Manager secret is configured correctly"""
    template.has_resource_properties("AWS::SecretsManager::Secret", {
        "GenerateSecretString": {
            "ExcludeCharacters": '"\\/@'
        }
    })
    
    template.has_resource("AWS::SecretsManager::Secret", {
        "UpdateReplacePolicy": "Delete",
        "DeletionPolicy": "Delete"
    })

def test_redshift_cluster_basic_properties(template):
    """Test basic Redshift cluster configuration"""
    template.has_resource_properties("AWS::Redshift::Cluster", {
        "ClusterIdentifier": "dev",
        "ClusterType": "single-node",
        "DBName": "dev",
        "MasterUsername": "admin",
        "NodeType": "dc2.8xlarge",
        "PubliclyAccessible": False
    })

def test_redshift_cluster_password_from_secret(template):
    """Test if Redshift cluster uses the secret for master password"""
    template.has_resource_properties("AWS::Redshift::Cluster", {
        "MasterUserPassword": {
            "Fn::Join": ["", [
                "{{resolve:secretsmanager:",
                Match.any_value(),  # Secret ARN
                ":SecretString:::}}"
            ]]
        }
    })

def test_redshift_cluster_subnet_configuration(template):
    """Test if Redshift cluster is configured with subnet group"""
    # Test subnet group exists and has correct properties
    template.has_resource_properties("AWS::Redshift::ClusterSubnetGroup", {
        "Description": "Redshift cluster subnet group",
        "SubnetIds": Match.array_equals([
            Match.object_like({"Ref": Match.string_like_regexp(".*PrivateSubnet1.*")}),
            Match.object_like({"Ref": Match.string_like_regexp(".*PrivateSubnet2.*")})
        ])
    })
    
    # Test cluster uses the subnet group
    template.has_resource_properties("AWS::Redshift::Cluster", {
        "ClusterSubnetGroupName": Match.object_like({
            "Ref": Match.string_like_regexp("RedshiftSubnetGroup.*")
        })
    })