import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from role_stack import CreateOpensearchRolesStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return CreateOpensearchRolesStack(app, "TestStack")

@pytest.fixture
def template(stack):
    return Template.from_stack(stack)

def test_opensearch_indexing_role_created(template):
    # Test if the IAM role is created with the correct name and path
    template.has_resource_properties("AWS::IAM::Role", {
        "RoleName": "OpenSearchServerlessDataIndexingRole"
    })

def test_role_assumable_by_lambda_with_condition(template):
    # Test if the role can be assumed by Lambda with the proper condition
    template_dict = template.to_json()
    template_props = template_dict["Resources"]["OpenSearchServerlessDataIndexingRole"]["Properties"]
    
    assumed_role = template_props.get("AssumeRolePolicyDocument")
    assert assumed_role, "No assumed role found"
    
    lambda_role = assumed_role["Statement"][0]
    possible_principal = [{'Service': 'lambda.amazonaws.com'}, {'Service': ['lambda.amazonaws.com']}]
    assert lambda_role["Principal"] in possible_principal, "Wrong configuration of lambda assumed role"
    assert lambda_role["Condition"] == {"StringEquals": {"aws:SourceAccount": {"Ref": "AWS::AccountId"}}}, "Wrong condition on AWS account id"


def test_role_has_required_opensearch_permissions(template):
    required_actions = [
        'aoss:APIAccessAll',
        'aoss:BatchGetCollection',
        'iam:ListUsers'
    ]
    observed_actions = []
    
    # Check each role's policies for the required actions
    found_actions = False
    for role in template.find_resources("AWS::IAM::Role").values():
        if "Policies" not in role["Properties"]:
            continue
            
        for policy in role["Properties"]["Policies"]:
            for statement in policy["PolicyDocument"]["Statement"]:
                if "Action" not in statement:
                    continue
                    
                actions = statement["Action"] if isinstance(statement["Action"], list) else [statement["Action"]]
                observed_actions.append(actions)
                if actions == required_actions:
                    found_actions = True
                    break
                    
    assert found_actions, f"Could not find statement containing all required actions: {required_actions}, only {observed_actions}"

def test_role_has_required_cloudwatch_permissions(template):
    required_actions = [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
    ]
    observed_actions = []
    
    # Check each role's policies for the required actions
    found_actions = False
    for role in template.find_resources("AWS::IAM::Role").values():
        if "Policies" not in role["Properties"]:
            continue
            
        for policy in role["Properties"]["Policies"]:
            for statement in policy["PolicyDocument"]["Statement"]:
                if "Action" not in statement:
                    continue
                    
                actions = statement["Action"] if isinstance(statement["Action"], list) else [statement["Action"]]
                observed_actions.append(actions)
                if actions == required_actions:
                    found_actions = True
                    break
                    
    assert found_actions, f"Could not find statement containing all required actions: {required_actions}, only {observed_actions}"

def test_role_has_managed_policies(template):
    # Test if the role has the managed policies attached
    template.has_resource_properties("AWS::IAM::Role", {
        "ManagedPolicyArns": [
            "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
        ]
    })

def test_role_has_tags(template):
    # Test if the role has the required tags
    template.has_resource_properties("AWS::IAM::Role", {
        "Tags": [
            {
                "Key": "Environment",
                "Value": "Production"
            }
        ]
    })