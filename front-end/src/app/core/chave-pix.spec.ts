import { describe, expect, it } from 'vitest';
import { mascaraChavePix } from './vendas';

describe('mascaraChavePix', () => {
  it('CPF enquanto digita e completo', () => {
    expect(mascaraChavePix('CPF', '1234')).toBe('123.4');
    expect(mascaraChavePix('CPF', '123456789012345')).toBe('123.456.789-01');
  });

  it('CNPJ', () => {
    expect(mascaraChavePix('CNPJ', '12345678000190')).toBe('12.345.678/0001-90');
    expect(mascaraChavePix('CNPJ', '123456')).toBe('12.345.6');
  });

  it('celular e fixo, inclusive a chave salva com +55', () => {
    expect(mascaraChavePix('TELEFONE', '47999990000')).toBe('(47) 99999-0000');
    expect(mascaraChavePix('TELEFONE', '4733330000')).toBe('(47) 3333-0000');
    expect(mascaraChavePix('TELEFONE', '+5547999990000')).toBe('(47) 99999-0000');
    expect(mascaraChavePix('TELEFONE', '4')).toBe('(4');
  });

  it('chave aleatória em minúsculas com hífens', () => {
    expect(mascaraChavePix('ALEATORIA', '123E4567E89B12D3A456426614174000')).toBe('123e4567-e89b-12d3-a456-426614174000');
    expect(mascaraChavePix('ALEATORIA', '123e4567-e8')).toBe('123e4567-e8');
  });

  it('e-mail sem espaços', () => {
    expect(mascaraChavePix('EMAIL', ' loja@pam.com ')).toBe('loja@pam.com');
  });
});
