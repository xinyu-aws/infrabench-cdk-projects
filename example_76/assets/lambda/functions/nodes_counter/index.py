"""
Copyright © Amazon.com and Affiliates.
This code is being licensed under the terms of the Amazon Software License available at https://aws.amazon.com/asl/.
"""

import os
from types import SimpleNamespace

from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from gremlin_python import statics
from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
from gremlin_python.process.anonymous_traversal import traversal


def GraphConnect(retry: int = 3):
    """
    This function establishes a connection to an Amazon Neptune graph database using Gremlin traversal.
    It configures AWS SigV4 authentication using environment variables and creates a remote connection
    with retry capability.

    Args:
        retry (int, optional): Number of connection retry attempts. Defaults to 3.

    Returns:
        tuple: A tuple containing:
            - g: Graph traversal source object
            - connection: DriverRemoteConnection object for the Neptune database

    Raises:
        Exception: If connection fails after all retry attempts

    Example:
        g, conn = GraphConnect()
        try:
            results = g.V().count().next()
        finally:
            conn.close()
    """
    try:
        # Create Connection
        statics.load_statics(globals())
        database_url = f"wss://{os.environ['NEPTUNE_ENDPOINT']}:8182/gremlin"

        service = "neptune-db"
        method = "GET"

        access_key = os.environ["AWS_ACCESS_KEY_ID"]
        secret_key = os.environ["AWS_SECRET_ACCESS_KEY"]
        region = os.environ["AWS_REGION"]
        session_token = os.environ["AWS_SESSION_TOKEN"]

        creds = SimpleNamespace(
            access_key=access_key,
            secret_key=secret_key,
            token=session_token,
            region=region,
        )

        request = AWSRequest(method=method, url=database_url, data=None)
        SigV4Auth(creds, service, region).add_auth(request)

        connection = DriverRemoteConnection(
            database_url,
            "g",
            pool_size=10,
            headers=dict(request.headers.items()),
            ssl=False,
        )
        g = traversal().withRemote(connection)

        return g, connection
    except Exception as e:
        if retry > 0:
            return GraphConnect(retry - 1)
        else:
            print("GraphConnect connection exception")
            raise e


def lambda_handler(event: dict, context: dict):
    """Handler for getting number of nodes in Neptune graph

    Args:
        event (dict): Lambda event
        context (dict): Lambda context

    Returns:
        dict: Number of nodes in Neptune graph
    """
    try:
        # Get connection to Neptune
        g, connection = GraphConnect()

        # List number of nodes
        num_nodes = g.V().count().next()

        # return response_data["body"]
        return {"status": "OK", "body": {"num_nodes": num_nodes}}

    except Exception as exc:
        raise exc
    finally:
        connection.close()
