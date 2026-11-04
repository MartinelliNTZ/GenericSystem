# Skill: Gerenciamento de Preferências (Preferences)

O sistema de preferências permite que cada ferramenta salve e recupere seu estado (configurações, últimos valores inseridos, filtros, etc.) de forma persistente em um arquivo JSON (`config/preferences.json`).

## 🛠️ Regra Geral

O uso do sistema de preferências é **obrigatório** para todas as ferramentas do Aetheris ToolBox.

- O `BasePlugin` inicializa automaticamente a variável `self.preferences`.
- Você **não** deve declarar ou instanciar `Preferences` no construtor da sua ferramenta.
- Você **deve** obrigatoriamente sobrescrever os métodos `load_prefs()` e `save_prefs()`.
- **⚠️ NÃO chame `self._build_ui()` nem `self.load_prefs()` manualmente no `__init__`** — o `BasePlugin.__init__` já chama ambos automaticamente.

## 📂 Como implementar

### 1. Carregamento (`load_prefs`)

O `BasePlugin.__init__` chama `self.load_prefs()` automaticamente **após** `_build_ui()`. Você só precisa sobrescrever o método no filho.

```python
def load_prefs(self) -> None:
    # O self.preferences já está disponível via BasePlugin
    # Recupera valores salvos. Se não existir, usa o default fornecido.
    texto = self.preferences.get("ultimo_comando", "")
    self._edit_comando.setText(texto)
    
    self.logger.debug("Preferências carregadas")
```

### 2. Persistência (`save_prefs`)
Deve ser chamado sempre que houver uma alteração importante (ex: clique em "Executar", alteração de parâmetros críticos ou fechamento da ferramenta).

```python
def save_prefs(self) -> None:
    # Define os valores no cache de memória
    self.preferences.set("ultimo_comando", self._edit_comando.text())
    self.preferences.set("execucoes_total", 42)
    
    # IMPORTANTE: Você deve chamar o save() para persistir no arquivo físico
    self.preferences.save()
    self.logger.info("Preferências salvas com sucesso")
```

## 🚀 Exemplo de Uso (Padrão BasePlugin)

```python
class MinhaTool(BasePlugin):
    def __init__(self, parent=None):
        super().__init__(tool_key="MinhaTool", parent=parent)
        # ⚠️ NÃO chame self._build_ui() nem self.load_prefs() aqui!
        # BasePlugin.__init__ já chama ambos automaticamente.
        # Apenas override _build_ui() e load_prefs() nos filhos.

    def _on_executar(self):
        self.save_prefs() # Salva antes de rodar a lógica
        self._processar()
```

## ✅ O que persistir?

Para melhorar a experiência do usuário (UX), sempre salve:
- Caminhos de arquivos e pastas selecionados recentemente.
- Valores numéricos em SpinBoxes.
- Textos em LineEdits que não sejam senhas.
- Estados de CheckBoxes e RadioButtons.
- Filtros de visualização ativos.

## 🗑️ Removendo preferências

`save_tool_prefs()` apenas **mescla** valores — nunca apaga chaves antigas. Quando
uma preferência deixa de existir, remova-a explicitamente:

```python
from utils.Preferences import Preferences

Preferences.remove_tool_prefs(self.tool_key, ["field_map"])
```

A remoção é aplicada no cache em memória e a gravação no disco acontece com o
mesmo debounce do save. Retorna `True` quando alguma chave foi realmente removida.

## ⚠️ O que NÃO persistir

Valores **derivados ou auto-preenchidos** (mapeamento de campos, campos sugeridos
a partir do arquivo selecionado, resultados calculados) **não** devem ser salvos:
na próxima abertura eles podem não fazer sentido para o novo arquivo e acabam
substituindo a preferência do usuário. Recalcule-os sempre a partir do estado atual.

## 🚫 Nunca persistir DURANTE a restauração

Restaurar preferências **não** pode gravar. No momento da restauração os widgets
ainda estão vazios e qualquer `save_prefs()` disparado no meio dela sobrescreve a
preferência com o valor VAZIO — o valor salvo nunca volta a ser carregado.

- Leia TODOS os valores para variáveis locais **antes** de aplicar qualquer um
  (`self.preferences.get(...)`): `self.preferences` é o MESMO dicionário que o
  `save_prefs()` do plugin reescreve.
- Envolva a aplicação (modo, widgets, paths) em `self._restoring = True/False` e
  faça os handlers de mudança (`_on_mode_changed`, `_on_input_changed`,
  `_on_manual_changed`) retornarem cedo enquanto `_restoring` estiver ativo.
- Caso real (`LimitesPlugin`): `_modo.set_selected(...)` emite `changed` → o
  handler persistia `vector_path` (vazio) e o `load_prefs` lia `""` logo depois —
  o vetor nunca era restaurado.

## 🔎 Validar antes de salvar

Só grave o que o campo realmente representa: um caminho INVÁLIDO (pasta ou
extensão que a ferramenta não lê) deve ser **descartado** (aviso no Console e no
log, sem inspecionar o arquivo) e a preferência mantém o último valor VÁLIDO; um
campo **vazio** é limpeza explícita e grava vazio.

---