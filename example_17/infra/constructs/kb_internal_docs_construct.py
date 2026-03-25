
from aws_cdk import (
    Duration,
    CustomResource,
    aws_s3 as s3,
    aws_lambda as lambda_,
    aws_s3_notifications as s3n,
    aws_opensearchserverless as os_serverless,
    aws_iam as iam,
    aws_bedrock as bedrock,
    custom_resources,
)
import json
from constructs import Construct

class KnowledgeBaseInternalDocsConstruct(Construct):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        source_bucket_name: str,
        source_path: str,
        account_id: str,
        region: str,
        oss_collection_name: str,
        knowledge_base_name: str,
        knowledge_base_description: str,
        embedding_model_id: str,
        layers: Construct,
        **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        
        # set up parameters
        self.source_bucket_name = source_bucket_name
        self.source_path = source_path
        self.account_id = account_id
        self.region = region
        self.oss_collection_name = oss_collection_name
        self.knowledge_base_name = knowledge_base_name
        self.knowledge_base_description = knowledge_base_description
        self.embedding_model_id = embedding_model_id

        embedding_model_arn = bedrock.FoundationModel.from_foundation_model_id(
            scope=self,
            _id='EmbeddingsModel',
            foundation_model_id=bedrock.FoundationModelIdentifier(embedding_model_id)).model_arn

        # set up OSS index
        base_lambda_policy = iam.ManagedPolicy.from_aws_managed_policy_name(
            managed_policy_name='service-role/AWSLambdaBasicExecutionRole')
        index_lambda_role = iam.Role(
            scope=self,
            id='IndexCreatorLambdaRole',
            assumed_by=iam.ServicePrincipal(
                'lambda.amazonaws.com'),
            managed_policies=[base_lambda_policy])
        
        # OpenSearch Serverless collection
        collection = os_serverless.CfnCollection(
            scope=self,
            id='AgentCollection',
            name=self.oss_collection_name,
            description='Internal documents embeddings store',
            standby_replicas='DISABLED',
            type='VECTORSEARCH')
        encryption_policy_document = json.dumps(
            {'Rules': [{'ResourceType': 'collection',
                        'Resource': [f'collection/{collection.name}']}],
             'AWSOwnedKey': True},
            separators=(',', ':'))
        encryption_policy = os_serverless.CfnSecurityPolicy(
            scope=self,
            id='CollectionEncryptionPolicy',
            name='assistant-col-encryption-policy',
            type='encryption',
            policy=encryption_policy_document)
        collection.add_dependency(encryption_policy)

        network_policy_document = json.dumps(
            [{'Rules': [{'Resource': [f'collection/{collection.name}'],
                         'ResourceType': 'dashboard'},
                        {'Resource': [f'collection/{collection.name}'],
                         'ResourceType': 'collection'}],
              'AllowFromPublic': True}], separators=(',', ':'))
        network_policy = os_serverless.CfnSecurityPolicy(
            scope=self,
            id='CollectionNetworkPolicy',
            name='assistant-col-network-policy',
            type='network',
            policy=network_policy_document)
        collection.add_dependency(network_policy)

        cust_res_lambda = lambda_.Function(
            self,
            id='CollectionIndexCreator',
            runtime=lambda_.Runtime.PYTHON_3_13,
            code=lambda_.Code.from_asset('assets/lambda/functions/collections'),
            handler='index.handler',
            timeout=Duration.seconds(300),
            role=index_lambda_role,
            layers=[layers.aws_lambda_powertools_layer, layers.requests_layer],
        )

        res_provider = custom_resources.Provider(
            scope=self,
            id='CustomResourceIndexCreator',
            on_event_handler=cust_res_lambda)

        # Index creator for CustomResouce for Amazon Titan for amazon.titan-embed-text-v2 model
        index_creator = CustomResource(
            scope=self,
            id='CustomCollectionIndexCreator',
            service_token=res_provider.service_token,
            properties={'collection': collection.name,
                        'endpoint': collection.attr_collection_endpoint,
                        'vector_index_name': 'bedrock-knowledge-base-default-index',
                        'vector_size': 1024,   # Depends on embeddings model
                        'metadata_field': 'AMAZON_BEDROCK_METADATA',
                        'text_field': 'AMAZON_BEDROCK_TEXT_CHUNK',
                        'vector_field': 'bedrock-knowledge-base-default-vector'})

        index_creator.node.add_dependency(collection)

        # add permissions to kb_role
        kb_role = iam.Role(
            scope=self,
            id='AgentKBRole',
            assumed_by=iam.ServicePrincipal('bedrock.amazonaws.com'))
        
        kb_role.add_to_policy(
            iam.PolicyStatement(
                actions=[
                    "s3:GetObject",
                    "s3:ListBucket"
                ],
                resources=[
                    f"arn:aws:s3:::{self.source_bucket_name}",
                    f"arn:aws:s3:::{self.source_bucket_name}/*"
                ]
            )
        )
        kb_role.add_to_policy(iam.PolicyStatement(
            sid='OpenSearchServerlessAPIAccessAllStatement',
            effect=iam.Effect.ALLOW,
            resources=[
                collection.attr_arn],
            actions=['aoss:APIAccessAll']))
        kb_role.add_to_policy(iam.PolicyStatement(
            sid='BedrockInvokeModelStatement',
            effect=iam.Effect.ALLOW,
            resources=[
                embedding_model_arn],
            actions=['bedrock:InvokeModel']))
        
        # Opensearch data access policy
        policy = json.dumps(
            [{'Rules':
              [{'Resource': [f'collection/{collection.name}'],
                'Permission': ['aoss:CreateCollectionItems',
                               'aoss:DeleteCollectionItems',
                               'aoss:UpdateCollectionItems',
                               'aoss:DescribeCollectionItems'],
                'ResourceType': 'collection'},
               {'Resource': [f'index/{collection.name}/*'],
                'Permission': ['aoss:CreateIndex',
                               'aoss:DeleteIndex',
                               'aoss:UpdateIndex',
                               'aoss:DescribeIndex',
                               'aoss:ReadDocument',
                               'aoss:WriteDocument'],
                'ResourceType': 'index'}],
              'Principal': [kb_role.role_arn, index_lambda_role.role_arn, ],
              'Description': 'Agent data policy'}]
              , separators=(',', ':'))
        data_access_policy = os_serverless.CfnAccessPolicy(
            scope=self,
            id='DataAccessPolicy',
            name='assistant-col-access-policy',
            type='data',
            policy=policy)
        collection.add_dependency(data_access_policy)

        # Give permissions to the Lambda Role to execute the AWS API operations
        index_lambda_role.add_to_policy(iam.PolicyStatement(
            sid='IndexCreationLambdaAccessPolicy',
            effect=iam.Effect.ALLOW,
            resources=[
                collection.attr_arn],
            actions=['aoss:APIAccessAll']))

        # Create the knowledge base in the collection using the provided FM model & role
        # wait for the collection to be created
        index_creator.node.add_dependency(collection)

        # Create Knowledge Base
        knowledge_base = bedrock.CfnKnowledgeBase(
            scope=self,
            id='KBforAgent',
            name=self.knowledge_base_name,
            description=self.knowledge_base_description,
            role_arn=kb_role.role_arn,
            knowledge_base_configuration={'type': 'VECTOR',
                                          'vectorKnowledgeBaseConfiguration': {
                                              'embeddingModelArn': embedding_model_arn}},
            storage_configuration={'type': 'OPENSEARCH_SERVERLESS',
                                   'opensearchServerlessConfiguration': {
                                       'collectionArn': collection.attr_arn,
                                       'vectorIndexName': 'bedrock-knowledge-base-default-index',
                                       'fieldMapping': {
                                           'metadataField': 'AMAZON_BEDROCK_METADATA',
                                           'textField': 'AMAZON_BEDROCK_TEXT_CHUNK',
                                           'vectorField': 'bedrock-knowledge-base-default-vector'
                                       },
                                       'vector_size': 1024
                                   }})
        knowledge_base.node.add_dependency(index_creator)

        # Create Knowlegebase datasource for provided S3 bucket
        s3Bucket = s3.Bucket.from_bucket_name(
            self,
            "ExistingKnowledgeBaseBucket",
            bucket_name=self.source_bucket_name
        )
        datasource = bedrock.CfnDataSource(
            scope=self,
            id='kb-datasource-id',
            name='internal-docs-source-bucket',
            knowledge_base_id=knowledge_base.attr_knowledge_base_id,
            data_source_configuration=bedrock.CfnDataSource.DataSourceConfigurationProperty(
                s3_configuration=bedrock.CfnDataSource.S3DataSourceConfigurationProperty(
                    bucket_arn=s3Bucket.bucket_arn,
                    inclusion_prefixes=[self.source_path]
                ),
            type='S3'),
            data_deletion_policy='RETAIN')

        # Create Lambda role to acess KB
        base_lambda_policy = iam.ManagedPolicy.from_aws_managed_policy_name(
            managed_policy_name='service-role/AWSLambdaBasicExecutionRole')
        
        kb_lambda_role = iam.Role(
            scope=self,
            id='KBSyncLambdaRole',
            assumed_by=iam.ServicePrincipal(
                'lambda.amazonaws.com'),
            managed_policies=[base_lambda_policy])
        
        kb_lambda_role.add_to_policy(iam.PolicyStatement(
            sid='SyncKBPolicy',
            effect=iam.Effect.ALLOW,
            resources=[
                knowledge_base.attr_knowledge_base_arn],
            actions=['bedrock:StartIngestionJob']))

        kb_sync_lambda = lambda_.Function(
            scope=self,
            id='SyncKB',
            runtime=lambda_.Runtime.PYTHON_3_13,
            code=lambda_.Code.from_asset('assets/lambda/functions/kb_sync'),
            handler='index.handler',
            timeout=Duration.seconds(300),
            role=kb_lambda_role,
            environment={'KNOWLEDGE_BASE_ID': knowledge_base.attr_knowledge_base_id,
                         'DATA_SOURCE_ID': datasource.attr_data_source_id},
            layers=[layers.aws_lambda_powertools_layer]
        )
        s3Bucket.add_event_notification(s3.EventType.OBJECT_CREATED,
                                        s3n.LambdaDestination(kb_sync_lambda),
                                        s3.NotificationKeyFilter(prefix=self.source_path))
        s3Bucket.add_event_notification(s3.EventType.OBJECT_REMOVED,
                                        s3n.LambdaDestination(kb_sync_lambda),
                                        s3.NotificationKeyFilter(prefix=self.source_path))
        self.knowledge_base = knowledge_base
        
        # To trigger initial data upload from the datasource, trigger SyncKB lamda with the following payload
        # {"Records": [{ "responseElements": {"x-amz-request-id": "manual-sync-request"}}]}
