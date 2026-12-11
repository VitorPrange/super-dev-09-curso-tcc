/**
 * Lê no nome do item da nota quantas unidades vêm numa embalagem do fornecedor, para o cadastro rápido (N2)
 * já sugerir o fator de conversão, a unidade de venda e um nome sem a parte da embalagem.
 *
 * Exemplos (nome da nota → sugestão):
 *   "WHI SACHE AD ATUM 20X85g"   (DP) → fator 20, "WHI SACHE AD ATUM 85G"
 *   "BISC CANINO 12 X 1KG"       (CX) → fator 12, "BISC CANINO 1KG"
 *   "COLEIRA ANTIPULGA CX C/12"  (CX) → fator 12, "COLEIRA ANTIPULGA"
 *   "PETISCO OSSO PCT 6UN"       (PC) → fator 6,  "PETISCO OSSO"
 *
 * É só sugestão: a pessoa confere e pode mudar tudo antes de salvar. Depois de salvo, o vínculo
 * (fornecedor + código do produto) guarda o fator, e as próximas notas já vêm com ele.
 */

export interface SugestaoEmbalagem {
  fator: number;
  nome: string;
  /** O pedaço do nome que indicou a embalagem, para mostrar na tela ("20X85G"). */
  trecho: string;
}

/** Unidades da nota que já são a unidade vendida: aí o nome descreve o produto, não uma caixa. */
const UNIDADES_SOLTAS = new Set(['UN', 'UND', 'UNID', 'KG', 'G', 'GR', 'L', 'LT', 'ML', 'M', 'MT']);

/** Palavras de embalagem que sobram no nome depois de tirar a quantidade ("CX C/12" → tira "CX" também). */
const PALAVRAS_EMBALAGEM = /\b(CX|CAIXA|DP|DISP|DISPLAY|FD|FARDO|PCT|PACOTE|EMB|KIT)\b\.?/g;

const MEDIDA = String.raw`\d+(?:[.,]\d+)?\s*(?:KG|GR|G|ML|LT|L|MG|M|CM|UN)\b`;

interface Regra {
  padrao: RegExp;
  /** O que fica no lugar do trecho no nome sugerido. */
  troca: (m: RegExpMatchArray) => string;
}

const REGRAS: Regra[] = [
  // 20X85G · 12 X 1KG · 6X1L: N embalagens de uma medida → fica só a medida.
  { padrao: new RegExp(String.raw`\b(\d{1,3})\s*X\s*(${MEDIDA})`), troca: (m) => m[2].replace(/\s+/g, '') },
  // C/12 · C/ 12UN · COM 12 UN
  { padrao: /\b(?:C\/|COM\s+)\s*(\d{1,3})\s*(?:UN|UND|UNID|UNIDADES|PC|PCS)?\b/, troca: () => '' },
  // 6UN · 12 UNID · 10 UNIDADES
  { padrao: /\b(\d{1,3})\s*(?:UN|UND|UNID|UNIDADES)\b/, troca: () => '' },
];

export function sugerirEmbalagem(nomeDaNota: string, unidadeDaNota: string): SugestaoEmbalagem | null {
  const unidade = unidadeDaNota.trim().toUpperCase();
  if (UNIDADES_SOLTAS.has(unidade)) return null;
  const nome = nomeDaNota.toUpperCase();
  for (const regra of REGRAS) {
    const m = nome.match(regra.padrao);
    if (!m) continue;
    const fator = Number(m[1]);
    if (!Number.isInteger(fator) || fator < 2 || fator > 500) continue;
    const limpo = (nome.slice(0, m.index) + ' ' + regra.troca(m) + ' ' + nome.slice(m.index! + m[0].length))
      .replace(PALAVRAS_EMBALAGEM, ' ')
      .replace(/\s+/g, ' ')
      .trim();
    return { fator, nome: limpo || nome.trim(), trecho: m[0].replace(/\s+/g, '') };
  }
  // DZ (dúzia) sem número no nome.
  if (unidade === 'DZ') return { fator: 12, nome: nome.replace(/\s+/g, ' ').trim(), trecho: 'DZ' };
  return null;
}
