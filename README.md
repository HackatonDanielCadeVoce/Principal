# Sistema de gestão da Defesa Civil de Pelotas

Modelagem conceitual e lógica para preparação, atendimento e recuperação de desastres naturais e situações individuais.

## Documentação

1. [Modelo e diagramas ER](docs/modelagem/modelo.md): conceitos, cardinalidades e organização por domínio.
2. [Dicionário de dados](docs/modelagem/dicionario.md): entidades, atributos, chaves e obrigatoriedade.
3. [Regras de integridade e acesso](docs/modelagem/regras.md): comportamento, histórico e integrações.
4. [Cenários de validação](docs/modelagem/validacao.md): exemplos e resultados esperados para revisar o modelo e orientar testes futuros.
5. [Implementação do banco](database/README.md): migrações PostgreSQL/PostGIS, catálogos iniciais, execução local e testes.

O banco está implementado na pasta `database/`, usando PostgreSQL com PostGIS. APIs e aplicação ainda não foram implementadas. As definições de integração dependem dos contratos efetivamente disponíveis para o chatbot e o CadÚnico.
