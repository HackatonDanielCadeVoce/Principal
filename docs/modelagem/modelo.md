# Modelo conceitual e lógico

## Objetivo e limites

Centralizar relatos do chatbot, famílias atendidas, protocolos, vistorias, recursos, abrigos e informações territoriais da Defesa Civil de Pelotas. O público consulta alertas, áreas e abrigos; a administração acessa os atendimentos conforme suas permissões.

O modelo cobre as três fases do desastre. A fase não é uma tabela nem um estado global: alertas e preparação podem coexistir com resgates, entregas e recuperação. A classificação `natural` ou `individual` pertence à ocorrência; os tipos descrevem o fenômeno ou a situação atendida.

Um **evento** representa um desastre coletivo, como uma enchente. Uma **ocorrência** representa uma situação concreta, como uma família afetada ou uma árvore em risco. Um **protocolo** representa o processo administrativo para tratar essa ocorrência. Ocorrências individuais dispensam evento; uma ocorrência pode originar vários protocolos.

Os diagramas usam Mermaid: `||` = exatamente um, `o|` = zero ou um, `o{` = zero ou muitos. A relação mostra primeiro o registro referenciado e depois os registros que contêm sua chave estrangeira. As tabelas associativas e os atributos estão detalhados no dicionário.

## Visão geral

```mermaid
erDiagram
    EventoDesastre o|--o{ Ocorrencia : contextualiza
    Local ||--o{ Ocorrencia : localiza
    Ocorrencia ||--o{ Protocolo : origina
    Ocorrencia ||--o{ FamiliaOcorrencia : registra
    Familia ||--o{ FamiliaOcorrencia : participa
    Pessoa ||--o{ MembroFamilia : integra
    Familia ||--o{ MembroFamilia : possui
    Protocolo ||--o{ Encaminhamento : coordena
    Protocolo ||--o{ Vistoria : investiga
    Protocolo ||--o{ Entrega : atende
    FamiliaOcorrencia ||--o{ Entrega : recebe
    EventoDesastre ||--o{ EventoArea : abrange
    AreaGeografica ||--o{ EventoArea : delimita
    Abrigo ||--o{ OperacaoAbrigo : opera
    OperacaoAbrigo ||--o{ Acolhimento : recebe
    RegistroExterno ||--o{ RegistroImportado : versiona
    RegistroImportado o|--o{ Ocorrencia : origina
```

## Ocorrências e processos

```mermaid
erDiagram
    EventoDesastre ||--o{ EventoTipo : possui
    TipoOcorrencia ||--o{ EventoTipo : caracteriza
    TipoOcorrencia ||--o{ Ocorrencia : tipifica
    EventoDesastre o|--o{ Ocorrencia : agrega
    Local ||--o{ Ocorrencia : situa
    Imovel o|--o{ Ocorrencia : identifica
    Ocorrencia ||--o{ Protocolo : abre
    UsuarioInterno o|--o{ Protocolo : responde
    Protocolo ||--o{ HistoricoProtocolo : registra
    Protocolo ||--o{ Encaminhamento : encaminha
    Orgao ||--o{ Encaminhamento : recebe
    Protocolo ||--o{ TarefaAtendimento : demanda
    Equipe o|--o{ TarefaAtendimento : executa
    ProcedimentoOperacional ||--o{ EtapaProcedimento : define
    EtapaProcedimento o|--o{ TarefaAtendimento : orienta
```

## Pessoas, locais e evidências

```mermaid
erDiagram
    Pessoa ||--o{ MembroFamilia : integra
    Familia ||--o{ MembroFamilia : possui
    Pessoa ||--o{ PessoaVulnerabilidade : apresenta
    CondicaoVulnerabilidade ||--o{ PessoaVulnerabilidade : classifica
    Local ||--o{ Imovel : localiza
    Familia ||--o{ ResidenciaFamilia : reside
    Imovel ||--o{ ResidenciaFamilia : abriga
    Familia ||--o{ FamiliaOcorrencia : participa
    Ocorrencia ||--o{ FamiliaOcorrencia : afeta
    Pessoa ||--o{ PessoaOcorrencia : participa
    Ocorrencia ||--o{ PessoaOcorrencia : envolve
    Ocorrencia ||--o{ Dano : registra
    Imovel o|--o{ Dano : sofre
    Protocolo ||--o{ Vistoria : demanda
    Imovel ||--o{ Vistoria : recebe
    Equipe o|--o{ Vistoria : realiza
    Protocolo ||--o{ SolicitacaoLaudo : processa
    Pessoa ||--o{ SolicitacaoLaudo : solicita
    Imovel ||--o{ SolicitacaoLaudo : referencia
    Protocolo ||--o{ DocumentoEmitido : produz
    Vistoria o|--o{ DocumentoEmitido : fundamenta
    SolicitacaoLaudo o|--o{ DocumentoEmitido : atende
    Arquivo ||--o{ DocumentoEmitido : armazena
    Ocorrencia ||--o{ OcorrenciaArquivo : comprova
    Arquivo ||--o{ OcorrenciaArquivo : vincula
    Dano ||--o{ DanoArquivo : comprova
    Arquivo ||--o{ DanoArquivo : vincula
    Vistoria ||--o{ VistoriaArquivo : comprova
    Arquivo ||--o{ VistoriaArquivo : vincula
```

## Coordenação e suprimentos

```mermaid
erDiagram
    Orgao ||--o{ Equipe : organiza
    Orgao ||--o{ UsuarioInterno : vincula
    Equipe ||--o{ MembroEquipe : possui
    UsuarioInterno ||--o{ MembroEquipe : integra
    Deposito o|--o{ MovimentacaoEstoque : origem
    Deposito o|--o{ MovimentacaoEstoque : destino
    Fornecedor o|--o{ MovimentacaoEstoque : fornece
    MovimentacaoEstoque ||--o{ ItemMovimentacao : contem
    Material ||--o{ ItemMovimentacao : identifica
    Protocolo ||--o{ Entrega : autoriza
    FamiliaOcorrencia ||--o{ Entrega : recebe
    Entrega ||--o{ ItemEntrega : contem
    Material ||--o{ ItemEntrega : identifica
    MovimentacaoEstoque o|--o| Entrega : efetiva
    Entrega o|--o{ MovimentacaoEstoque : recebe_devolucao
    Arquivo o|--o{ Entrega : comprova
```

## Território, ambiente e abrigos

```mermaid
erDiagram
    EventoDesastre ||--o{ EventoArea : abrange
    AreaGeografica ||--o{ EventoArea : delimita
    FonteDados ||--o{ AreaGeografica : informa
    Local ||--o{ Abrigo : situa
    Orgao ||--o{ Abrigo : administra
    Abrigo ||--o{ OperacaoAbrigo : disponibiliza
    EventoDesastre o|--o{ OperacaoAbrigo : motiva
    OperacaoAbrigo ||--o{ Acolhimento : recebe
    Familia ||--o{ Acolhimento : utiliza
    Acolhimento ||--o{ PessoaAcolhida : registra
    Pessoa ||--o{ PessoaAcolhida : participa
    FonteDados ||--o{ ObservacaoAmbiental : fornece
    FonteDados ||--o{ PrevisaoAmbiental : fornece
    FonteDados ||--o{ AlertaPublico : fundamenta
    AlertaPublico ||--o{ AlertaArea : abrange
    AreaGeografica ||--o{ AlertaArea : delimita
    AlertaPublico ||--o{ AlertaEvento : referencia
    EventoDesastre ||--o{ AlertaEvento : contextualiza
```

## Integrações e acesso

```mermaid
erDiagram
    SistemaOrigem ||--o{ LoteImportacao : envia
    SistemaOrigem ||--o{ RegistroExterno : identifica
    RegistroExterno ||--o{ RegistroImportado : versiona
    LoteImportacao ||--o{ RegistroImportado : agrupa
    RegistroImportado o|--o{ Pessoa : origina
    RegistroImportado o|--o{ Familia : origina
    RegistroImportado o|--o{ Arquivo : origina
    RegistroImportado o|--o{ Ocorrencia : origina
    RegistroImportado ||--o{ VinculoImportacao : rastreia
    Pessoa o|--o{ ConsultaCadUnico : consulta
    Familia o|--o{ ConsultaCadUnico : consulta
    SistemaOrigem ||--o{ ConsultaCadUnico : fornece
    UsuarioInterno ||--o{ UsuarioPerfil : recebe
    PerfilAcesso ||--o{ UsuarioPerfil : concede
    PerfilAcesso ||--o{ PerfilPermissao : possui
    Permissao ||--o{ PerfilPermissao : define
    UsuarioInterno o|--o{ Auditoria : executa
    Auditoria ||--o{ HistoricoDado : preserva
```

`VinculoImportacao` referencia explicitamente um destino entre pessoa, família, ocorrência ou arquivo; permite rastrear atualizações posteriores sem substituir a origem inicial desses registros. A autoria de outras entidades é registrada pela auditoria.

## Decisões de implementação futura

- Identificadores internos independem de CPF, número de protocolo e identificadores externos.
- Geometrias usam referência WGS84/SRID 4326; cálculos em metros exigem transformação adequada ou tipo geográfico.
- Capacidade de abrigos é medida em pessoas; quantidades de materiais usam a unidade do cadastro do material.
- Anexos e respostas brutas das integrações usam armazenamento privado; o banco guarda referências e metadados.
- Não se presume acesso direto ao CadÚnico nem se define um algoritmo de previsão. A modelagem registra consultas e dados de fontes autorizadas.
- Retenção, base de tratamento, contratos externos, catálogo inicial de procedimentos e permissões específicas por órgão precisam ser definidos antes da entrada em produção. Essas pendências não alteram a estrutura conceitual apresentada.
