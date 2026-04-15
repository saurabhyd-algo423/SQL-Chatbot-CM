import json # To load the file
# Import Azure OpenAI
from langchain_openai import AzureOpenAIEmbeddings
from langchain_community.vectorstores.azuresearch import AzureSearch
from azure.search.documents.indexes.models import SearchableField, SearchField, SearchFieldDataType, SimpleField
from vision_chatbot_config import Config
import csv
from langchain_core.documents import Document
import pandas as pd
# configuring models
config = Config()

# Use AzureOpenAIEmbeddings with an Azure account
embeddings = AzureOpenAIEmbeddings(
    azure_deployment=config.openai["embed_model_deployment_name"],
    openai_api_version=config.openai["openai_api_version"],
    azure_endpoint=config.secrets["openai"]["openai_endpoint"],
    api_key=config.secrets["openai"]["openai_api_key"],
)

# Define the Document class
class Document:
    def __init__(self, page_content, metadata):
        """
        Initializes a new Document object with the provided page content and metadata.
        Parameters:
            page_content (str): The content of the page.
            metadata (str): The metadata associated with the document.
        """
        self.page_content = page_content
        self.metadata = metadata

    def __repr__(self): # formating the json data in document format with meta data information
        return f"Document(page_content='{self.page_content}', metadata={self.metadata})"

# mentioning fields for table grouping 
fields = [SimpleField(name="id", type=SearchFieldDataType.String, key=True, filterable=True,), 
          SearchableField(name="content", type=SearchFieldDataType.String, searchable=True,), 
          SearchField(name="content_vector", type=SearchFieldDataType.Collection(SearchFieldDataType.Single), searchable=True, vector_search_dimensions=3072, vector_search_profile_name="myHnswProfile",),
          SearchableField(name="metadata", type=SearchFieldDataType.String, searchable=True,), 
          SimpleField(name="table_grouping", type=SearchFieldDataType.String, filterable=True,),]

def load_index():
    """
    A function to load the index using AzureSearch with the specified endpoints, keys, and index names.
    Returns the vector store table and vector store columns.
    """
    vector_store_table = AzureSearch(azure_search_endpoint=config.secrets["search"]["searchai_endpoint"],
                                      azure_search_key=config.secrets["search"]["searchai_api_key"],
                                      index_name=config.search["index_table_name"],
                                      embedding_function=embeddings.embed_query)

    vector_store_columns = AzureSearch(azure_search_endpoint=config.secrets["search"]["searchai_endpoint"],
                                       azure_search_key=config.secrets["search"]["searchai_api_key"],
                                        index_name=config.search["index_column_name"],
                                        embedding_function=embeddings.embed_query)
    
    vector_store_few_shot = AzureSearch(azure_search_endpoint=config.secrets["search"]["searchai_endpoint"],
                                       azure_search_key=config.secrets["search"]["searchai_api_key"],
                                        index_name=config.search["few_shot_index_name"],
                                        embedding_function=embeddings.embed_query)
    
    vector_store_business_logic_index = AzureSearch(azure_search_endpoint=config.secrets["search"]["searchai_endpoint"],
                                    azure_search_key=config.secrets["search"]["searchai_api_key"],
                                    index_name=config.search["B_logic_index_name"],
                                    embedding_function=embeddings.embed_query)
    
    return vector_store_table, vector_store_columns, vector_store_few_shot, vector_store_business_logic_index

def load_jsonl_file_table(file_path_table):
    """
    A function that loads a JSONL file, processes each line, and appends the content with metadata into a list of documents.
    Parameters:
        file_path (str): The path to the JSONL file to load.
    Returns:
        list: A list of Document objects containing page content and metadata for each line in the JSONL file.
    """
    documents = []
    with open(file_path_table, 'r') as file:
        for seq_num, line in enumerate(file, start=1):
            if line.strip():  # Check if the line is not empty
                try:
                    json_data = json.loads(line, strict=False)
                except json.JSONDecodeError as e:
                    print(f"Error parsing JSON: {e}")
                    continue
                description = json_data.pop('description')
                metadata = {
                    'dataset_name': json_data['dataset_name'],
                    'table_name': json_data['table_name'],
                    'table_grouping': json_data['table_grouping'],
                    'primary_keys': json_data['primary_keys'],
                    'table_relationships': json_data['table_relationships'],
                    'sample_data': json_data['sample_data'],                    
                    'source_path': file_path_table,
                    'seq_num': seq_num
                }
                page_content = json.dumps(description)
                documents.append(Document(page_content=page_content, metadata=metadata))
    return documents

def load_jsonl_file_column(file_path_column):
    """
    A function that loads a JSONL file, processes each line, and appends the content with metadata into a list of documents.
    Parameters:
        file_path (str): The path to the JSONL file to load.
    Returns:
        list: A list of Document objects containing page content and metadata for each line in the JSONL file.
    """
    documents = []
    with open(file_path_column, 'r') as file:
        for seq_num, line in enumerate(file, start=1):
            if line.strip():  # Check if the line is not empty
                try:
                    json_data = json.loads(line, strict=False)
                except json.JSONDecodeError as e:
                    print(f"Error parsing JSON: {e}")
                    continue
                description = json_data.pop('description')
                metadata = {
                    'dataset_name': json_data['dataset_name'],
                    'table_name': json_data['table_name'],
                    'column_name': json_data['column_name'],
                    'data_type': json_data['data_type'],
                    'source_path': file_path_column,
                    'seq_num': seq_num,
                }
                page_content = json.dumps(description)
                documents.append(Document(page_content=page_content, metadata=metadata))
    return documents

# This function is used to load the few shot example queries
def load_csv_file(file_path):  
    documents = []
    with open(file_path, 'r', newline='', encoding='utf-8') as file:
        csv_reader = csv.DictReader(file)
        for row_num, row in enumerate(csv_reader, start=1):
            question = row['question']
            answer = row['answer']
            metadata = {
                'answer': answer,
                'source': file_path,
                'row_num': row_num
                }
            documents.append(Document(page_content=question, metadata=metadata))
    
    return documents

def convert_excel_to_csv(excel_path, output_path):
    df = pd.read_excel(excel_path)
    df = df[["Question", "Query"]]
    df.columns = ["question", "answer"]
    df.to_csv(output_path, index=False)


# This function is used to load the business logic files
def load_txt_file(file_path_blogic):  
    documents = []
    with open(file_path_blogic, "r") as f:
        a = f.read()
    b = a.split("\n\n")
    b = ["\n".join(x.split("\n")[2:])[11:] for x in b]
    for bl in b:
        documents.append(Document(page_content=bl, metadata=''))    
    return documents

# Creating indexes of the data
def create_index():
    """
    A function that creates an index by loading table, column information, , embedding and indexing the data.
    Returns a success message upon completion.
    """
    vector_store_table, vector_store_columns, vector_store_few_shot, vector_store_business_logic_index = load_index()
    print("Done creating index_names")
    # Embed and index table info
    documents_table = load_jsonl_file_table(file_path_table=config.schema_path['documents_table_path'])
    vector_store_table.add_documents(documents=documents_table)
    print("Count of table document: ", len(documents_table))

    # Embed and index columns info
    documents_column = load_jsonl_file_column(file_path_column=config.schema_path['documents_column_path'])
    vector_store_columns.add_documents(documents=documents_column)
    print("Count of columns document: ", len(documents_column))
    
    convert_excel_to_csv(excel_path = config.schema_path['few_shot_excel_path'], output_path= config.schema_path['few_shot_csv_path'])
    documents_few_shot = load_csv_file(file_path = config.schema_path['few_shot_csv_path'])
    vector_store_few_shot.add_documents(documents=documents_few_shot)
    print("Number of few shot documents added: ", len(documents_few_shot))
    
    documents_blogic = load_txt_file(file_path_blogic = config.schema_path['business_logic_file'])
    vector_store_business_logic_index.add_documents(documents=documents_blogic)
    print("Number of Blogic documents added: ", len(documents_blogic))
    
    return vector_store_table, vector_store_columns, vector_store_few_shot, vector_store_business_logic_index


