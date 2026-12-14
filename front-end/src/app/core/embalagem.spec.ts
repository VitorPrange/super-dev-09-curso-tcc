import { describe, expect, it } from 'vitest';
import { sugerirEmbalagem } from './embalagem';

describe('sugerirEmbalagem', () => {
  it('lê "20X85g" num display', () => {
    expect(sugerirEmbalagem('WHI SACHE AD ATUM 20X85g', 'DP')).toEqual({ fator: 20, nome: 'WHI SACHE AD ATUM 85G', trecho: '20X85G' });
  });

  it('lê o item da nota real com o código no meio do nome', () => {
    expect(sugerirEmbalagem('SACHE WHISKAS LV20PG16 AD.CARNE 20X85g', 'DP')?.nome).toBe('SACHE WHISKAS LV20PG16 AD.CARNE 85G');
  });

  it('aceita espaços e decimais', () => {
    expect(sugerirEmbalagem('BISC CANINO 12 X 1,5KG', 'CX')).toEqual({ fator: 12, nome: 'BISC CANINO 1,5KG', trecho: '12X1,5KG' });
  });

  it('lê C/12 e tira a palavra da caixa', () => {
    expect(sugerirEmbalagem('COLEIRA ANTIPULGA CX C/12', 'CX')).toEqual({ fator: 12, nome: 'COLEIRA ANTIPULGA', trecho: 'C/12' });
  });

  it('lê 6UN', () => {
    expect(sugerirEmbalagem('PETISCO OSSO PCT 6UN', 'PC')?.fator).toBe(6);
  });

  it('dúzia sem número no nome', () => {
    expect(sugerirEmbalagem('OVO CAIPIRA', 'DZ')?.fator).toBe(12);
  });

  it('não sugere quando a nota já vem por unidade, kg ou litro', () => {
    expect(sugerirEmbalagem('WHI SACHE AD ATUM 20X85g', 'UN')).toBeNull();
    expect(sugerirEmbalagem('MILHO 25KG', 'KG')).toBeNull();
  });

  it('não sugere sem embalagem no nome', () => {
    expect(sugerirEmbalagem('RACAO BOVINA 25KG', 'SC')).toBeNull();
  });

  it('ignora fator 1', () => {
    expect(sugerirEmbalagem('ADUBO 1X50KG', 'SC')).toBeNull();
  });
});
