
from typing import Any, Dict
from aws_cdk import (
    Stack,
    Aws
)
from constructs import Construct

from infra.constructs.lambda_layers_construct import LambdaLayers
from infra.constructs.feedback_db_construct import FeedbackDatabaseConstruct
from infra.constructs.kb_internal_docs_construct import KnowledgeBaseInternalDocsConstruct

class InsightsGatheringStack(Stack):

    def __init__(self, scope: Construct, construct_id: str, config: Dict[str, Any], **kwargs) -> None:
        description = "Insights Gathering stack"
        super().__init__(scope, construct_id, description=description, **kwargs)

        ## **************** Lambda layers ****************
        self.layers = LambdaLayers(self, construct_id)

        ## **************** Aurora Database for Feedback Data ****************
        self.feedback_db = FeedbackDatabaseConstruct(
            self,
            "FeedbackDB",
            source_bucket_name=config["source_bucket"],
            source_path=config["processed_feedback_path"],
            feedback_table_name=config["feedback_table_name"],
            layers=self.layers
        )

        ## **************** Internal Documents Bedrock Knowledge Base ****************
        self.knowledge_base = KnowledgeBaseInternalDocsConstruct(
            self,
            "InternalDocsKnowledgeBase",
            source_bucket_name=config["source_bucket"],
            source_path=config["knowledge_base_source_path"],
            account_id=Aws.ACCOUNT_ID,
            region=Aws.REGION,
            oss_collection_name=config["oss_collection_name"],
            knowledge_base_name=config["knowledge_base_name"],
            knowledge_base_description=config["knowledge_base_description"],
            embedding_model_id=config["embedding_model_id"],
            layers=self.layers
        ) 