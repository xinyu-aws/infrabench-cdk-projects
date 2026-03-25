import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
import json
from stack.cdk import ImageContentSearchStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return ImageContentSearchStack(app, "TestStack")

@pytest.fixture
def template(stack):
    template_obj = Template.from_stack(stack)
    return template_obj


def test_aurora_serverless_cluster_created(template):
    template.resource_count_is("AWS::RDS::DBCluster", 1)

def test_aurora_serverless_engine_config(template):
    template.has_resource_properties("AWS::RDS::DBCluster", {
        "Engine": "aurora-mysql",
        "EngineMode": "serverless",
        "EnableHttpEndpoint": True
    })

def test_database_name(template):
    template.has_resource_properties("AWS::RDS::DBCluster", {
        "DatabaseName": "images_labels"
    })

def test_deletion_protection(template):
    template.has_resource_properties("AWS::RDS::DBCluster", {
        "DeletionProtection": False
    })

def test_scaling_configuration(template):
    template.has_resource_properties("AWS::RDS::DBCluster", {
        "ScalingConfiguration": {
            "AutoPause": True,
            "MinCapacity": 2,
            "MaxCapacity": 8,
            "SecondsUntilAutoPause": 1800
        }
    })

def test_database_credentials(template):
    template.has_resource_properties("AWS::RDS::DBCluster", {
        "MasterUsername": {
            "Fn::Join": [
                "",
                [
                    "{{resolve:secretsmanager:",
                    {"Ref": Match.string_like_regexp("ICSDATABASESECRET.*")},
                    ":SecretString:username::}}"
                ]
            ]
        },
        "MasterUserPassword": {
            "Fn::Join": [
                "",
                [
                    "{{resolve:secretsmanager:",
                    {"Ref": Match.string_like_regexp("ICSDATABASESECRET.*")},
                    ":SecretString:password::}}"
                ]
            ]
        }
    })

def test_database_secret_created(template):
    template.resource_count_is("AWS::SecretsManager::Secret", 1)
    template.has_resource_properties("AWS::SecretsManager::Secret", {
        "Name": "rds-db-credentials/image-content-search-rds-secret",
        "GenerateSecretString": {
            "GenerateStringKey": "password",
            "SecretStringTemplate": "{\"username\": \"dba\"}",
            "ExcludePunctuation": True,
            "ExcludeCharacters": "/@\" \\'",
            "RequireEachIncludedType": True
        }
    })

def test_secret_attached_to_cluster(template):
    template.has_resource_properties("AWS::SecretsManager::SecretTargetAttachment", {
        "SecretId": {"Ref": Match.string_like_regexp("ICSDATABASESECRET.*")},
        "TargetId": {"Ref": "ICSDATABASE"},
        "TargetType": "AWS::RDS::DBCluster"
    })

def test_secret_target_attachment_depends_on_cluster(template):
    template_dict = template.to_json()
    for resource_id, resource in template_dict.get("Resources", {}).items():
        if resource.get("Type") == "AWS::SecretsManager::SecretTargetAttachment":
            depends_on = resource.get("DependsOn", [])
            assert "ICSDATABASE" in depends_on, "SecretTargetAttachment should depend on the database cluster"
            return
    assert False, "No SecretTargetAttachment resource found"

