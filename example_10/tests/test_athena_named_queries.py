import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
import re
import json
from athena_s3_glue.athena_s3_glue_stack import AthenaS3GlueStack

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    return AthenaS3GlueStack(app, "TestStack")

@pytest.fixture
def template(stack):
    return Template.from_stack(stack)

def test_product_events_by_date_query_created(template):
    template.has_resource_properties("AWS::Athena::NamedQuery", {
        "Database": Match.string_like_regexp("log-database"),
        "QueryString": Match.string_like_regexp("SELECT.*FROM.*products.*WHERE.*date"),
        "Name": "product-events-by-date"
    })

def test_user_events_by_date_query_created(template):
    template.has_resource_properties("AWS::Athena::NamedQuery", {
        "Database": Match.string_like_regexp("log-database"),
        "QueryString": Match.string_like_regexp("SELECT.*FROM.*users.*WHERE.*date"),
        "Name": "user-events-by-date"
    })

def test_all_events_by_userid_query_created(template):
    template.has_resource_properties("AWS::Athena::NamedQuery", {
        "Database": Match.string_like_regexp("log-database"),
        "QueryString": Match.string_like_regexp("WHERE.*userid"),
        "Name": "all-events-by-userId"
    })


def test_named_queries_use_correct_workgroup(template):
    print("\nAthena Named Queries:")
    for resource in template.to_json()["Resources"].items():
        if resource[1]["Type"] == "AWS::Athena::NamedQuery":
            print(f"\n{resource[0]}:")
            print(resource[1])

    for query_name in ["product-events-by-date", "user-events-by-date", "all-events-by-userId"]:
        template.has_resource_properties("AWS::Athena::NamedQuery", {
            "WorkGroup": "log-auditing",
            "Name": query_name
        })


