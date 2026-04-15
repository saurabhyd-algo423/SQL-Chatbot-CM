from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient
class Config:
    def __init__(self):
        self._init_key_vault()
        self._load_secrets()
        self._load_static_configs()
 
    def _init_key_vault(self):
        key_vault_name = "mbiopenaidevvault"
        key_vault_uri = f"https://{key_vault_name}.vault.azure.net/"
        credential = DefaultAzureCredential()
        self._secret_client = SecretClient(vault_url=key_vault_uri, credential=credential)
 
    def _load_secrets(self):
        """
        Load all the key vault secrets.
        """
        self.secrets = {}
        # Azure OpenAI credentials
        try:
            openai = {
                "openai_api_key": self._secret_client.get_secret("openaiapi-key").value,
                "openai_endpoint": self._secret_client.get_secret("openai-endpoint").value,
            }
        except Exception as f:
            print(f"Error loading Azure OpenAI credentials: {f}")
            
            
        self.secrets["openai"] = openai
        # Azure Search credentials
        try:
            search = {
                "searchai_api_key": self._secret_client.get_secret("aisearch-admin-key").value,
                "searchai_endpoint": self._secret_client.get_secret("aisearch-endpoint").value,
            }
        except Exception as f:
            print(f"Error loading Azure Search credentials: {f}")
                      
        self.secrets["search"] = search
        # Azure Storage credentials
        try:
            storage_account_name = self._secret_client.get_secret("storageaccount-name").value
            storage_account_key = self._secret_client.get_secret("storageaccount-key").value
            storage = {
                "storage_account_name": storage_account_name,
                "storage_account_key": storage_account_key,
                "connection_string": f"DefaultEndpointsProtocol=https;AccountName={storage_account_name};AccountKey={storage_account_key};EndpointSuffix=core.windows.net"
            }
        except Exception as f:
            print(f"Error loading Azure Storage credentials: {f}")
                        
        self.secrets["storage"] = storage
        # Azure Synapse credentials
        try:
            synapse = {
                "server_name": self._secret_client.get_secret("synapse-servername").value,
                "password": self._secret_client.get_secret("synapse-password").value,
                "database": self._secret_client.get_secret("synapse-database").value,
                "user_name": self._secret_client.get_secret("synapse-username").value,
            }
        except Exception as f:
            print(f"Error loading Azure Synapse credentials: {f}")
            
        self.secrets["synapse"] =  synapse 

    def _load_static_configs(self):
        # Search details
        self.search = {
            "index_table_name" : "tables_improved_2",
            "index_column_name" : "columns_improved_2",
            "few_shot_index_name" : "nl_sql_index",
            "B_logic_index_name" : "blogic_index_test1"
        }
        # Model details
        self.openai = {
            "model_name": "gpt-4o",
            "model_deployment_name": "gpt-4o",
            "embed_model_name": "text-embedding-3-large",
            "embed_model_deployment_name": "embed3_large",
            "openai_api_version": '2023-07-01-preview',
            "temperature": 0.1
        }
        self.driver = {
            "driver_name": "{ODBC Driver 17 for SQL Server}"
            }
        # Storage path
        self.storage = {
            "AZURE_CONTAINER_NAME": "mail-dev"
        }
        # Schema path
        self.schema_path = {
            "documents_table_path": "Schemas/tables_improved.jsonl",
            "documents_column_path": "Schemas/columns_improved.jsonl",
            "few_shot_excel_path" : "additional_files/few_shot_queries_questions.xlsx",
            "few_shot_csv_path" : "additional_files/few_shot_queries_converted.csv",
            "business_logic_file" : "additional_files/blogic02.txt"
        }
        # Number of documents to be retrieved
        self.documents_retriew = {
            "No_of_table": 5,
            "No_of_column": 20,
            "No_of_fewshot": 3,
            "No_of_b_logic": 5
            
        }
        # Prompt template version
        self.prompt_template_version = "v_8.2"
        self.prompt_template_version_b_logic = "bl_p4"
        self.prompt_template_version_sql_evaluate = "sql_evaluate"
