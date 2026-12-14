import { describe, expect, it } from 'vitest';
import { Abreviacao, expandir } from './abreviacoes';

const lista: Abreviacao[] = [
  { id: 1, curta: 'WHI', longa: 'WHISKAS', vezes: 7 },
  { id: 2, curta: 'AD', longa: 'ADULTO', vezes: 5 },
];

describe('expandir', () => {
  it('troca as abreviações conhecidas e conta o que trocou', () => {
    expect(expandir('WHI SACHE AD SALMAO 85G', lista)).toEqual({
      texto: 'WHISKAS SACHE ADULTO SALMAO 85G',
      trocas: ['WHI → WHISKAS', 'AD → ADULTO'],
    });
  });

  it('separa o ponto entre palavras', () => {
    expect(expandir('SACHE WHISKAS LV20PG16 AD.CARNE', lista).texto).toBe('SACHE WHISKAS LV20PG16 ADULTO CARNE');
  });

  it('só troca palavra inteira', () => {
    expect(expandir('ADUBO 50KG', lista)).toEqual({ texto: 'ADUBO 50KG', trocas: [] });
  });
});
