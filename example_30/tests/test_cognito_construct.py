import pathlib
import sys
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest

# add source directory to import path
ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC  = ROOT / "back-end"
sys.path.append(str(SRC))

from backend.stack_constructs.cognito_constructs import CognitoConstruct


# ─────────────── CDK fixtures ───────────────
@pytest.fixture
def app():
    return cdk.App()


@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")


@pytest.fixture
def template(stack):
    CognitoConstruct(stack, "TestCognito", region="us-east-1")
    return Template.from_stack(stack)

def test_user_pool_created(template):
    template.resource_count_is("AWS::Cognito::UserPool", 1)


def test_user_pool_security_and_password_policy(template):
    template.has_resource_properties(
        "AWS::Cognito::UserPool",
        {
            "UserPoolAddOns": {"AdvancedSecurityMode": "ENFORCED"},
            "Policies": {
                "PasswordPolicy": {
                    "MinimumLength": 8,
                    "RequireLowercase": True,
                    "RequireUppercase": True,
                    "RequireNumbers": True,
                    "RequireSymbols": True,
                }
            },
        },
    )


def test_user_pool_client_created(template):
    template.resource_count_is("AWS::Cognito::UserPoolClient", 1)

def test_identity_pool_created_and_closed_to_unauth(template):
    template.has_resource_properties(
        "AWS::Cognito::IdentityPool",
        {"AllowUnauthenticatedIdentities": False},
    )


def test_identity_provider_registered(template):
    # The provider list must reference both the client ID and pool provider name
    template.has_resource_properties(
        "AWS::Cognito::IdentityPool",
        {
            "CognitoIdentityProviders": Match.array_with(
                [
                    Match.object_like(
                        {
                            "ClientId": Match.any_value(),
                            "ProviderName": Match.any_value(),
                        }
                    )
                ]
            )
        },
    )


def test_token_role_mapping(template):
    template.has_resource_properties(
        "AWS::Cognito::IdentityPoolRoleAttachment",
        {
            "RoleMappings": {
                "mapping": {
                    "Type": "Token",
                    "AmbiguousRoleResolution": "AuthenticatedRole",
                }
            }
        },
    )


def test_iam_roles_count(template):
    template.resource_count_is("AWS::IAM::Role", 2)