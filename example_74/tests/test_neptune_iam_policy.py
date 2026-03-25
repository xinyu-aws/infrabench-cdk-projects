import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from infra.neptune_construct.neptune import NeptuneConstruct
import aws_cdk.aws_ec2 as ec2


@pytest.fixture
def app():
    return cdk.App()


@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")


@pytest.fixture
def mock_vpc(stack):
    return ec2.Vpc(
        stack,
        "TestVPC",
        max_azs=2,
        subnet_configuration=[
            ec2.SubnetConfiguration(
                name="Private",
                subnet_type=ec2.SubnetType.PRIVATE_ISOLATED,
                cidr_mask=24,
            )
        ],
    )


@pytest.fixture
def template(stack, mock_vpc):
    # Create the Neptune construct
    construct = NeptuneConstruct(
        stack,
        "TestNeptune",
        vpc=mock_vpc,
    )
    return Template.from_stack(stack)


def test_lambda_has_neptune_permissions(template):
    """Test that the Lambda function's role has the Neptune permissions attached"""
    template_json = template.to_json()

    # Find the IAM policy for the CountNodes Lambda
    found_policy = False
    for resource_id, resource in template_json.get("Resources", {}).items():
        if resource.get(
            "Type"
        ) == "AWS::IAM::Policy" and "CountNodesServiceRole" in resource.get(
            "Properties", {}
        ).get("PolicyName", ""):
            # Get the policy statements
            statements = (
                resource.get("Properties", {})
                .get("PolicyDocument", {})
                .get("Statement", [])
            )

            # Check for Neptune permissions
            neptune_statement = None
            for statement in statements:
                if "neptune-db:connect" in statement.get("Action", []):
                    neptune_statement = statement
                    break

            assert neptune_statement is not None, (
                "Neptune permissions not found in policy"
            )

            # Verify the Neptune permissions
            assert neptune_statement["Effect"] == "Allow"
            assert set(neptune_statement["Action"]) == {
                "neptune-db:connect",
                "neptune-db:ReadDataViaQuery",
            }

            # Verify the resource ARN structure
            resource_arn = neptune_statement["Resource"]
            assert isinstance(resource_arn, dict)
            assert resource_arn.get("Fn::Join")[0] == ""
            arn_parts = resource_arn.get("Fn::Join")[1]
            assert arn_parts[0] == "arn:aws:neptune-db:"
            assert {"Ref": "AWS::Region"} in arn_parts
            assert {"Ref": "AWS::AccountId"} in arn_parts

            # Verify the role attachment
            roles = resource.get("Properties", {}).get("Roles", [])
            assert len(roles) == 1
            assert "CountNodesServiceRole" in resource.get("Properties", {}).get(
                "PolicyName", ""
            )

            found_policy = True
            break

    assert found_policy, "CountNodes Lambda IAM policy not found"
