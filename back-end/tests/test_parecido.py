from app.servicos.parecido import normalizar, parecido


def test_normalizar():
    assert normalizar("SAL MINERAL BOVINO 25 KG") == "sal mineral bovino 25kg"
    assert normalizar("Ração p/ cães 15kg") == "racao caes 15kg"


def test_parecido():
    assert parecido("SAL MINERAL BOVINO 25KG", "Sal mineral 25 kg") >= 0.75
    assert parecido("RACAO BOVINA ENGORDA 25KG", "Ração bovina engorda 25 kg") >= 0.75
    assert parecido("FARELO DE SOJA 10KG", "Milho triturado 25 kg") < 0.75
    assert parecido("RACAO CAES 15KG", "Ração gatos 15 kg") < 0.75
