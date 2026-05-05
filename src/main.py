from pyspark.sql.types import DecimalType
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
import pandas as pd
import os
import sys

os.environ['HADOOP_HOME'] = "C:\\Hadoop"
os.environ['PYSPARK_PYTHON'] = sys.executable
os.environ['PYSPARK_DRIVER_PYTHON'] = sys.executable
sys.path.append("C:\\Hadoop\\bin")

def create_spark_session():
    return SparkSession.builder \
        .appName("TransparenciaCeara2025") \
        .config("spark.sql.shuffle.partitions", "1") \
        .config("spark.driver.host", "127.0.0.1") \
        .config("spark.sql.execution.arrow.pyspark.enabled", "true") \
        .config("spark.driver.maxResultSize", "2g") \
        .config("spark.driver.extraJavaOptions", 
                "-Djava.security.manager=allow "
                "--add-opens=java.base/java.lang=ALL-UNNAMED "
                "--add-opens=java.base/java.net=ALL-UNNAMED "
                "--add-opens=java.base/java.util=ALL-UNNAMED "
                "--add-opens=java.base/sun.nio.ch=ALL-UNNAMED") \
        .getOrCreate()


def extract_data(spark):
    """Extração Padronizada: Ambos os arquivos agora são CSV na camada Bronze."""
    
    path_receitas = "data/raw/receitas_poder_executivo_2025_1_12.csv"
    path_despesas = "data/raw/despesas_poder_executivo_2025_1_12.csv"

    print("📖 Lendo bases padronizadas da camada Bronze...")
    
    df_receitas = spark.read.option("header", "true") \
        .option("sep", ";") \
        .option("encoding", "iso-8859-1") \
        .option("inferSchema", "true") \
        .csv(path_receitas)

    df_despesas = spark.read.option("header", "true") \
        .option("sep", ";") \
        .option("encoding", "utf-8") \
        .option("inferSchema", "true") \
        .csv(path_despesas)

    return df_receitas, df_despesas

def transform_data(spark, df_receitas, df_despesas):
    """Transformação Avançada com Enriquecimento de Dados."""
    formato_moeda = DecimalType(18, 2)
    
    titulos_receita = [
        "RECEITA REALIZADA",
        "FUNDEB",
        "TRANSFERÊNCIAS CONSTITUCIONAIS E LEGAIS A MUNICÍPIOS",
        "TRANSFERÊNCIAS CONSTITUCIONAIS A MUNICÍPIOS"
    ]

    # Filtros de integridade
    receitas_realizadas = df_receitas.filter(F.col("Título").isin(titulos_receita))
    despesas_validas = df_despesas.filter(F.col("Orçamento pago") > 0)
    despesas_regionais = despesas_validas.filter(F.col("Região administrativa") != "ESTADO DO CEARÁ")

    # Saldo Consolidado
    receita_mensal = receitas_realizadas.groupBy("Mês").agg(
        F.sum("Valor do débito").cast(formato_moeda).alias("total_receita")
    )
    despesa_mensal = df_despesas.groupBy("Mês").agg(
        F.sum("Orçamento pago").cast(formato_moeda).alias("total_despesa")
    )
    dm_saldo = receita_mensal.join(despesa_mensal, "Mês", "inner") \
        .withColumn("saldo", (F.col("total_receita") - F.col("total_despesa")).cast(formato_moeda)) \
        .orderBy("Mês")

    # Eficiência orçamentária
    dm_eficiencia = despesas_validas.groupBy("Secretaria", "Mês").agg(
        F.sum("Orçamento inicial").cast(formato_moeda).alias("planejado"),
        F.sum("Orçamento pago").cast(formato_moeda).alias("executado")
    )

    # Detalhando por função
    dm_funcao = despesas_validas.groupBy("Função", "Mês").agg(
        F.sum("Orçamento pago").cast(formato_moeda).alias("total_gasto")
    )

    # Det. por subfunlção
    dm_subfuncao = despesas_validas.groupBy("Função", "Subfunção", "Mês").agg(
        F.sum("Orçamento pago").cast(formato_moeda).alias("total_gasto")
    )

    # Visão regional enriquecida
    dm_regiao_base = despesas_regionais.groupBy("Região administrativa", "Mês").agg(
        F.sum("Orçamento pago").cast(formato_moeda).alias("total_investido")
    )

    dm_regiao_base = despesas_regionais.groupBy("Região administrativa", "Mês").agg(
        F.sum("Orçamento pago").cast(formato_moeda).alias("total_investido")
    )

    return {
        "saldo_mensal": dm_saldo,
        "gastos_funcao": dm_funcao,
        "eficiencia_secretaria": dm_eficiencia,
        "subfuncoes_detalhe": dm_subfuncao,
        "investimento_regiao": dm_regiao_base
    }

def load_data(dict_dfs, base_path="data/gold"):
    """Salva os múltiplos datamarts."""
    for nome_tabela, df in dict_dfs.items():
        caminho_final = f"{base_path}/{nome_tabela}"
        df.write.mode("overwrite").parquet(caminho_final)
        print(f"Datamart '{nome_tabela}' salvo em: {caminho_final}")

# Execução Principal
if __name__ == "__main__":
    spark = create_spark_session()
    try:
        print("🚀 Iniciando Pipeline Big Data...")
        df_rec, df_desp = extract_data(spark)
        
        df_final_dict = transform_data(spark, df_rec, df_desp)
        populacao_data = {
            "Região administrativa": [
                "GRANDE FORTALEZA", "CARIRI", "SERTÃO DE SOBRAL", "LITORAL OESTE", 
                "SERRA DA IBIAPABA", "SERTÃO CENTRAL", "VALE DO JAGUARIBE", "CENTRO SUL", 
                "LITORAL NORTE", "MACIÇO DO BATURITÉ", "SERTÃO DE CANINDÉ", 
                "SERTÃO DOS CRATEÚS", "LITORAL LESTE", "SERTÃO DOS INHAMUNS"
            ],
            "populacao": [4100000, 1000000, 500000, 385000, 300000, 300000, 250000, 250000, 200000, 150000, 120000, 120000, 100000, 80000]
        }
        pdf_pop = pd.DataFrame(populacao_data)

        for name, df_spark in df_final_dict.items():
            print(f"📦 Persistindo Datamart: {name}...")
            
            pdf_gold = df_spark.repartition(1).toPandas()
            
            if name == "investimento_regiao":
                pdf_gold["total_investido"] = pdf_gold["total_investido"].astype(float)
                
                pdf_gold = pdf_gold.merge(pdf_pop, on="Região administrativa", how="left")
                
                pdf_gold["investimento_per_capita"] = (pdf_gold["total_investido"] / pdf_gold["populacao"]).round(2)
            
            dir_path = f"data/gold/{name}"
            if not os.path.exists(dir_path): os.makedirs(dir_path)
            pdf_gold.to_parquet(f"{dir_path}/data.parquet", index=False)
            print(f"✔️ Arquivo '{name}' gerado com sucesso.")

    except Exception as e:
        print(f"❌ Erro crítico: {e}")
    finally:
        spark.stop()