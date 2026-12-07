# Testes obsoletos (dez/2026)

Testes de recursos encerrados (marketplace de advogados e médicos, laudos, mural, chat jurídico — hoje respondem 410)
e testes que dependem deles. Foram separados para a revisão completa ficar mais rápida; nada foi apagado.
A pasta é ignorada pelo pytest (`norecursedirs` em pytest.ini). Para rodar um deles: `pytest tests/obsoletos/<arquivo>.py`.

Também estão aqui testes que não carregam mais sozinhos: dependem de arquivos temporários de antigas rodadas
(/tmp/iter20_user.json, /tmp/it133_ui.json) ou importam um teste do marketplace encerrado.
