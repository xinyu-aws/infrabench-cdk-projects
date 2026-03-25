import aws_cdk as cdk
from aws_cdk.assertions import Template, Match
import pytest
import importlib

# Import the stack from app.py
module = importlib.import_module('app')
EMRClusterStack = getattr(module, 'EMRClusterStack')

@pytest.fixture
def app():
    return cdk.App()

@pytest.fixture
def stack(app):
    # Create the stack with required parameters
    return EMRClusterStack(
        app,
        "test-emr-cluster",
        s3_log_bucket="test-log-bucket",
        s3_script_bucket="test-script-bucket",
        spark_script="test-script.py"
    )

@pytest.fixture
def template(stack):
    return Template.from_stack(stack)

def test_emr_cluster_created(template):
    # Test that the EMR cluster is created
    template.resource_count_is("AWS::EMR::Cluster", 1)

def test_emr_cluster_instance_groups(template):
    # Test instance groups configuration
    template.has_resource_properties(
        "AWS::EMR::Cluster",
        {
            "Instances": {
                "CoreInstanceGroup": {
                    "InstanceCount": 3,
                    "InstanceType": "m4.large",
                    "Market": "SPOT"
                },
                "MasterInstanceGroup": {
                    "InstanceCount": 1,
                    "InstanceType": "m4.large",
                    "Market": "SPOT"
                },
                "KeepJobFlowAliveWhenNoSteps": False
            }
        }
    )

def test_emr_cluster_applications(template):
    # Test that Spark application is configured
    template.has_resource_properties(
        "AWS::EMR::Cluster",
        {
            "Applications": Match.array_with([{"Name": "Spark"}])
        }
    )

def test_emr_cluster_release_label(template):
    # Test EMR release label
    template.has_resource_properties(
        "AWS::EMR::Cluster",
        {
            "ReleaseLabel": "emr-6.0.0"
        }
    )

def test_emr_cluster_configurations(template):
    # Test cluster configurations
    template.has_resource_properties(
        "AWS::EMR::Cluster",
        {
            "Configurations": Match.array_with([
                # Python 3 for PySpark
                Match.object_like({
                    "Classification": "spark-env",
                    "Configurations": Match.array_with([
                        Match.object_like({
                            "Classification": "export",
                            "ConfigurationProperties": Match.object_like({
                                "PYSPARK_PYTHON": "/usr/bin/python3",
                                "PYSPARK_DRIVER_PYTHON": "/usr/bin/python3"
                            })
                        })
                    ])
                }),
                # Apache Arrow enabled
                Match.object_like({
                    "Classification": "spark-defaults",
                    "ConfigurationProperties": Match.object_like({
                        "spark.sql.execution.arrow.enabled": "true"
                    })
                }),
                # Maximize resource allocation
                Match.object_like({
                    "Classification": "spark",
                    "ConfigurationProperties": Match.object_like({
                        "maximizeResourceAllocation": "true"
                    })
                })
            ])
        }
    )
