import { completar, lerDecimal, mascarar, textoDecimal } from './mascaras';

describe('mascarar', () => {
  it('documentos e códigos, pela metade e completos', () => {
    expect(mascarar('cnpj', '123456')).toBe('12.345.6');
    expect(mascarar('cnpj', '12345678000190999')).toBe('12.345.678/0001-90');
    expect(mascarar('cep', '89110')).toBe('89110');
    expect(mascarar('cep', '89110-000')).toBe('89110-000');
    expect(mascarar('ncm', '38089324')).toBe('3808.93.24');
    expect(mascarar('codigo', '789 1000-100103')).toBe('7891000100103');
  });

  it('telefone fixo, celular e com o 55 na frente', () => {
    expect(mascarar('telefone', '4733330000')).toBe('(47) 3333-0000');
    expect(mascarar('telefone', '47999990000')).toBe('(47) 99999-0000');
    expect(mascarar('telefone', '+55 47 99999-0000')).toBe('(47) 99999-0000');
    expect(mascarar('telefone', '5599999')).toBe('(55) 9999-9'); // DDD 55 (RS)
  });

  it('dinheiro com milhar e no máximo dois centavos', () => {
    expect(mascarar('dinheiro', '95')).toBe('95');
    expect(mascarar('dinheiro', '1234567,899')).toBe('1.234.567,89');
    expect(mascarar('dinheiro', ',5')).toBe('0,5');
    expect(mascarar('dinheiro', 'abc')).toBe('');
    expect(completar('dinheiro', '1.234')).toBe('1.234,00');
    expect(completar('dinheiro', '95,5')).toBe('95,50');
    expect(completar('dinheiro', '')).toBe('');
  });

  it('quantidade, percentual, fator e inteiro', () => {
    expect(mascarar('quantidade', '1500,1234')).toBe('1500,123');
    expect(mascarar('quantidade', '05')).toBe('5');
    expect(mascarar('percentual', '12345,678')).toBe('123,67');
    expect(mascarar('fator', '0,04167')).toBe('0,0416');
    expect(mascarar('inteiro', '30,5 dias')).toBe('30');
    expect(completar('quantidade', '2,')).toBe('2');
  });

  it('texto ↔ número', () => {
    expect(textoDecimal(2.5)).toBe('2,5');
    expect(textoDecimal(321.061)).toBe('321,061'); // 321 kg, não 321 mil
    expect(textoDecimal(-0.488)).toBe('-0,488');
    expect(textoDecimal(1500)).toBe('1500');
    expect(textoDecimal(0)).toBe('0');
    expect(textoDecimal(null)).toBe('');
    expect(lerDecimal('2,5')).toBe(2.5);
    expect(lerDecimal(' ')).toBeNull();
  });
});
