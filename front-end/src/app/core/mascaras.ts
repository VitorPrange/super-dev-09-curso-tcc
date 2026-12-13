/**
 * Máscaras dos campos do sistema. Funções puras: recebem o que foi digitado e devolvem o texto formatado.
 * Quem liga isto a um <input> é a diretiva `mascara` (shared/mascara.ts).
 */
export type Mascara =
  | 'cnpj' | 'cpf' | 'telefone' | 'cep' | 'ncm' | 'codigo' // só números, com pontuação fixa
  | 'dinheiro' | 'percentual' | 'quantidade' | 'fator' | 'inteiro'; // valores

export function soDigitos(texto: string): string {
  return texto.replace(/\D/g, '');
}

/** Encaixa os dígitos nos '0' do molde: ('12345', '00.000-0') → '12.345'. O separador só entra quando há dígito depois. */
function encaixar(digitos: string, molde: string): string {
  let saida = '';
  let pendente = '';
  let i = 0;
  for (const c of molde) {
    if (i >= digitos.length) break;
    if (c === '0') {
      saida += pendente + digitos[i++];
      pendente = '';
    } else pendente += c;
  }
  return saida;
}

/** (47) 3333-0000 ou (47) 99999-0000. Aceita o número com o 55 do Brasil na frente. */
function telefone(texto: string): string {
  let d = soDigitos(texto);
  if (d.startsWith('55') && (texto.trim().startsWith('+') || d.length > 11)) d = d.slice(2);
  d = d.slice(0, 11);
  return encaixar(d, d.length <= 10 ? '(00) 0000-0000' : '(00) 00000-0000');
}

/** Número com vírgula: no máximo `inteiros` dígitos antes e `casas` depois. */
function decimal(texto: string, inteiros: number, casas: number, milhar: boolean): string {
  const [antes, ...resto] = texto.replace(/[^\d,]/g, '').split(',');
  let parteInteira = antes.replace(/^0+(?=\d)/, '').slice(0, inteiros);
  if (!parteInteira && !resto.length) return '';
  if (milhar) parteInteira = parteInteira.replace(/\B(?=(\d{3})+$)/g, '.');
  return casas && resto.length ? `${parteInteira || '0'},${resto.join('').slice(0, casas)}` : parteInteira;
}

export function mascarar(tipo: Mascara, texto: string): string {
  switch (tipo) {
    case 'cnpj': return encaixar(soDigitos(texto), '00.000.000/0000-00');
    case 'cpf': return encaixar(soDigitos(texto), '000.000.000-00');
    case 'telefone': return telefone(texto);
    case 'cep': return encaixar(soDigitos(texto), '00000-000');
    case 'ncm': return encaixar(soDigitos(texto), '0000.00.00');
    case 'codigo': return soDigitos(texto).slice(0, 14); // código de barras (GTIN)
    case 'dinheiro': return decimal(texto, 8, 2, true);
    case 'percentual': return decimal(texto, 3, 2, false);
    case 'quantidade': return decimal(texto, 9, 3, false);
    case 'fator': return decimal(texto, 8, 4, false);
    case 'inteiro': return decimal(texto, 3, 0, false);
  }
}

/** Ao sair do campo: "95" → "95,00" em dinheiro; vírgula sobrando no fim some nos outros. */
export function completar(tipo: Mascara, texto: string): string {
  if (tipo !== 'dinheiro') return texto.replace(/,$/, '');
  if (!texto) return '';
  const [inteiro, centavos = ''] = texto.split(',');
  return `${inteiro},${centavos.padEnd(2, '0')}`;
}

/** 2.5 → "2,5": para preencher um campo e para mostrar quantidade, fator ou percentual na tela. */
export function textoDecimal(n: number | null | undefined): string {
  return n == null ? '' : String(n).replace('.', ',');
}

/** "2,5" → 2.5; vazio ou inválido → null. */
export function lerDecimal(texto: string): number | null {
  const t = texto.trim().replace(',', '.');
  return t === '' || isNaN(Number(t)) ? null : Number(t);
}

/** Centavos → "1.240,00", para preencher um campo de dinheiro. */
export function campoReais(centavos: number): string {
  return (centavos / 100).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
