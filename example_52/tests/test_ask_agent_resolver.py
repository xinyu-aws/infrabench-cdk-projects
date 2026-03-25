
import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
from infra.graphql_api_construct.api_auth_construct import ApiAuthConstruct

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return cdk.Stack(app, "TestStack")

@pytest.fixture
def template(stack):
    construct = ApiAuthConstruct(
        stack, 
        "TestApiAuth",
        agent_id="test-agent-id",
        agent_alias_id="test-alias-id",
        region="us-east-1",
        account="123456789012",
        redirect_uri="https://example.com"
    )
    return Template.from_stack(stack)

def test_ask_agent_resolver(template):
    template.has_resource_properties(
        "AWS::AppSync::Resolver",
        {
            "TypeName": "Mutation",
            "FieldName": "askAgent",
            "DataSourceName": Match.any_value(),
            "Kind": "UNIT",
            "RequestMappingTemplate": Match.string_like_regexp('.*"question": \$util\.toJson\(\$context\.arguments\.question\).*'),
            "RequestMappingTemplate": Match.string_like_regexp('.*"sessionId": \$util\.toJson\(\$context\.arguments\.sessionId\).*'),
            "ResponseMappingTemplate": Match.string_like_regexp('.*\$util\.toJson\(\$ctx\.result\).*')
        }
    )

def test_ask_agent_datasource(template):
    template.has_resource_properties(
        "AWS::AppSync::DataSource",
        {
            "Type": "AWS_LAMBDA",
            "LambdaConfig": {
                "LambdaFunctionArn": {
                    "Fn::GetAtt": [
                        Match.string_like_regexp("AskAgentHandler*"),
                        "Arn"
                    ]
                }
            }
        }
    )
