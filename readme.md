# 🏛️ BI Transparência - Ceará 2025

Dashboard inteligente para análise de dados orçamentários do Estado do Ceará, utilizando **Big Data** para transformar dados brutos em insights de gestão.

## 🚀 Tecnologias Utilizadas
- **Processamento:** Apache Spark (PySpark)
- **Armazenamento:** Camada Gold em Parquet (Colunar)
- **Interface:** Streamlit
- **Visualização:** Plotly Express
- **Estatística:** Regressão Linear (OLS) para tendências

## 🏗️ Arquitetura
O projeto segue a **Arquitetura Medallion**:
1. **Bronze:** Dados crus do Portal da Transparência.
2. **Silver:** Limpeza e normalização via Spark.
3. **Gold:** Datamarts otimizados com cálculo de Investimento Per Capita.

## 🛠️ Como Executar
1. Instale as dependências: `pip install -r requirements.txt`
2. Configure o Hadoop/Winutils no seu ambiente Windows.
3. Processe o pipeline: `python src/main.py`
4. Inicie o dashboard: `streamlit run grafico.py`