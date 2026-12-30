# Dashboard inteligente de vendas

## Requisitos
- Python 3.10 ou superior
- Ollama (opcional, para conversa com IA local)

## Instalação
```bash
pip install -r requirements.txt
```

## Iniciar o dashboard
Deixe `app.py` e `base de vendas.xlsx` na mesma pasta e execute:
```bash
streamlit run app.py
```

## Ativar a conversa inteligente
1. Instale o Ollama: https://ollama.com/
2. Inicie o Ollama.
3. Baixe um modelo com suporte a chamadas de ferramentas, por exemplo:
```bash
ollama pull qwen2.5:3b
```
4. No painel lateral, mantenha `qwen2.5:3b` e `http://localhost:11434`.

Sem Ollama, o dashboard e os cálculos continuam funcionando; apenas a conversa por IA fica indisponível.

## Regra de cálculo
Os indicadores e agregações são calculados em Python com pandas. O modelo recebe apenas as saídas das funções e produz a explicação. Não recebe permissão para criar ou alterar números.
