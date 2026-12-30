
import json
import requests
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Dashboard inteligente de vendas", page_icon="📊", layout="wide")

@st.cache_data
def load_data(file):
    data = pd.read_excel(file)
    data.columns = [str(c).strip() for c in data.columns]
    required = ["NÚMERO DO PEDIDO", "DATA DO PEDIDO", "VALOR DA VENDA", "CATEGORIA"]
    missing = [c for c in required if c not in data.columns]
    if missing:
        raise ValueError("Colunas ausentes: " + ", ".join(missing))
    data["DATA DO PEDIDO"] = pd.to_datetime(data["DATA DO PEDIDO"], errors="coerce")
    data["VALOR DA VENDA"] = pd.to_numeric(data["VALOR DA VENDA"], errors="coerce")
    data = data.dropna(subset=["NÚMERO DO PEDIDO", "DATA DO PEDIDO", "VALOR DA VENDA", "CATEGORIA"])
    return data

def brl(v):
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

def calculate_summary(data):
    n = int(data["NÚMERO DO PEDIDO"].nunique())
    revenue = float(data["VALOR DA VENDA"].sum())
    return {"receita_total": revenue, "pedidos": n, "ticket_medio": revenue/n if n else 0}

def calculate_monthly(data):
    x = data.assign(MES=data["DATA DO PEDIDO"].dt.to_period("M").astype(str))
    out = x.groupby("MES", as_index=False).agg(receita=("VALOR DA VENDA","sum"), pedidos=("NÚMERO DO PEDIDO","nunique"))
    return out.to_dict(orient="records")

def calculate_categories(data):
    out = data.groupby("CATEGORIA", as_index=False).agg(receita=("VALOR DA VENDA","sum"), pedidos=("NÚMERO DO PEDIDO","nunique"))
    out["ticket_medio"] = out.apply(lambda r: r["receita"]/r["pedidos"] if r["pedidos"] else 0, axis=1)
    return out.sort_values("receita", ascending=False).to_dict(orient="records")

def calculate_top_month(data):
    rows = calculate_monthly(data)
    return max(rows, key=lambda r:r["receita"]) if rows else {}

TOOLS = [
 {"type":"function","function":{"name":"resumo_vendas","description":"Calcula receita total, quantidade de pedidos e ticket médio para os dados filtrados.","parameters":{"type":"object","properties":{},"required":[]}}},
 {"type":"function","function":{"name":"receita_mensal","description":"Calcula a receita e quantidade de pedidos agrupadas por mês.","parameters":{"type":"object","properties":{},"required":[]}}},
 {"type":"function","function":{"name":"desempenho_categorias","description":"Calcula receita, pedidos e ticket médio por categoria/modalidade de pagamento.","parameters":{"type":"object","properties":{},"required":[]}}},
 {"type":"function","function":{"name":"melhor_mes","description":"Identifica o mês com maior receita.","parameters":{"type":"object","properties":{},"required":[]}}}
]

def run_tool(name, data):
    funcs = {
      "resumo_vendas": lambda: calculate_summary(data),
      "receita_mensal": lambda: calculate_monthly(data),
      "desempenho_categorias": lambda: calculate_categories(data),
      "melhor_mes": lambda: calculate_top_month(data)
    }
    if name not in funcs:
        return {"erro":"Função não reconhecida"}
    return funcs[name]()

def ask_ollama(question, data, model, url):
    messages = [
      {"role":"system","content":"Você é um analista de vendas. Para responder perguntas quantitativas, escolha uma das ferramentas disponíveis. Nunca calcule, estime ou invente números. Use exclusivamente os resultados retornados pelas ferramentas Python. Se a pergunta não puder ser respondida com essas ferramentas, diga isso claramente. O filtro de categoria já está aplicado aos dados."},
      {"role":"user","content":question}
    ]
    response = requests.post(url.rstrip("/")+"/api/chat", json={"model":model,"messages":messages,"tools":TOOLS,"stream":False}, timeout=120)
    response.raise_for_status()
    msg = response.json().get("message", {})
    tool_calls = msg.get("tool_calls", [])
    if not tool_calls:
        return msg.get("content","Não consegui identificar uma consulta quantitativa.")
    outputs = []
    for call in tool_calls:
        fn = call.get("function", {})
        name = fn.get("name")
        result = run_tool(name, data)
        messages.append({"role":"assistant","tool_calls":[call]})
        messages.append({"role":"tool","name":name,"content":json.dumps(result, ensure_ascii=False, default=str)})
        outputs.append(result)
    final = requests.post(url.rstrip("/")+"/api/chat", json={"model":model,"messages":messages,"stream":False}, timeout=120)
    final.raise_for_status()
    return final.json().get("message",{}).get("content","Os cálculos foram concluídos, mas o modelo não retornou uma explicação.")

st.title("📊 Dashboard inteligente de vendas")
st.caption("Python calcula os indicadores. O modelo de IA apenas seleciona as funções e explica os resultados.")

with st.sidebar:
    st.header("Configurações")
    uploaded = st.file_uploader("Base de vendas (.xlsx ou .csv)", type=["xlsx","csv"])
    st.divider()
    st.subheader("IA local (Ollama)")
    model = st.text_input("Modelo instalado", "qwen2.5:3b")
    ollama_url = st.text_input("Endereço Ollama", "http://localhost:11434")
    st.caption("A IA local não exige chave de API. É necessário instalar e iniciar o Ollama e baixar um modelo compatível com ferramentas.")

default_path = "base de vendas.xlsx"
source = uploaded if uploaded is not None else default_path
try:
    if uploaded is not None:
        data = load_data(uploaded)
    else:
        data = load_data(default_path)
except Exception as e:
    st.error(f"Não foi possível abrir a base: {e}")
    st.stop()

categories = ["Todas"] + sorted(data["CATEGORIA"].dropna().astype(str).unique().tolist())
with st.sidebar:
    category_filter = st.selectbox("Categoria", categories, index=0)

filtered = data if category_filter == "Todas" else data[data["CATEGORIA"].astype(str)==category_filter]
summary = calculate_summary(filtered)
c1,c2,c3 = st.columns(3)
c1.metric("Receita total", brl(summary["receita_total"]))
c2.metric("Pedidos", f'{summary["pedidos"]:,}'.replace(",", "."))
c3.metric("Ticket médio", brl(summary["ticket_medio"]))

st.subheader("Receita por mês")
monthly = pd.DataFrame(calculate_monthly(filtered))
if monthly.empty:
    st.info("Não há dados para o filtro selecionado.")
else:
    st.bar_chart(monthly.set_index("MES")["receita"], use_container_width=True)
    with st.expander("Ver tabela mensal"):
        st.dataframe(monthly, use_container_width=True, hide_index=True)

left,right = st.columns(2)
with left:
    st.subheader("Desempenho por categoria")
    cat = pd.DataFrame(calculate_categories(filtered))
    st.dataframe(cat, use_container_width=True, hide_index=True)
with right:
    st.subheader("Dados da base")
    st.write(f"**Registros:** {len(filtered)}")
    st.write(f"**Período:** {filtered['DATA DO PEDIDO'].min():%d/%m/%Y} a {filtered['DATA DO PEDIDO'].max():%d/%m/%Y}" if len(filtered) else "**Período:** sem dados")
    st.write(f"**Categorias disponíveis:** {data['CATEGORIA'].nunique()}")

st.divider()
st.subheader("💬 Converse com seus dados")
st.write("Exemplos: “Qual categoria teve maior receita?”, “Qual foi o melhor mês?” ou “Mostre a receita mensal”.")
if "chat" not in st.session_state:
    st.session_state.chat = []
for item in st.session_state.chat:
    with st.chat_message(item["role"]):
        st.markdown(item["content"])
question = st.chat_input("Faça uma pergunta sobre as vendas...")
if question:
    st.session_state.chat.append({"role":"user","content":question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        try:
            answer = ask_ollama(question, filtered, model, ollama_url)
            st.markdown(answer)
        except requests.exceptions.ConnectionError:
            answer = "Não consegui conectar ao Ollama. Inicie o Ollama e confirme o endereço em Configurações. Os indicadores e gráficos continuam funcionando normalmente."
            st.warning(answer)
        except Exception as e:
            answer = f"Não foi possível concluir a conversa: {e}"
            st.error(answer)
    st.session_state.chat.append({"role":"assistant","content":answer})
