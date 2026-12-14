import { Directive, ElementRef, effect, inject, input } from '@angular/core';
import { Mascara, completar, lerDecimal, mascarar, textoDecimal } from '../core/mascaras';

/**
 * Máscara enquanto digita: `<input mascara="cnpj" …>`. Formata antes do `(input)` da tela, que já recebe o texto pronto.
 * Em campo ligado a um número, use `[numero]` no lugar de `[value]`: ele só reescreve o campo quando o número muda
 * de fato, senão a vírgula de "2," sumiria no meio da digitação.
 */
@Directive({
  selector: 'input[mascara]',
  host: { '(input)': 'formatar($event)', '(change)': 'sair()' },
})
export class CampoMascara {
  readonly mascara = input.required<Mascara | null>();
  readonly numero = input<number | null>();

  private readonly campo = inject<ElementRef<HTMLInputElement>>(ElementRef).nativeElement;

  constructor() {
    effect(() => {
      const n = this.numero();
      if (n === undefined) return;
      const atual = lerDecimal(this.campo.value);
      // Campo apagado vale zero para a tela; não escreve "0" enquanto a pessoa ainda está nele.
      if (atual === n || (atual === null && n === 0 && document.activeElement === this.campo)) return;
      this.campo.value = textoDecimal(n);
    });
  }

  protected formatar(evento: Event): void {
    const tipo = this.mascara();
    if (!tipo) return;
    const texto = this.comVirgula(evento as InputEvent, tipo);
    const cursor = this.campo.selectionStart ?? texto.length;
    const novo = mascarar(tipo, texto);
    if (novo === this.campo.value) return;
    const noFim = cursor >= texto.length;
    const antes = contar(texto.slice(0, cursor));
    this.campo.value = novo;
    // O cursor fica depois do mesmo número em que estava, não pula para o fim.
    let posicao = noFim ? novo.length : 0;
    if (!noFim) for (let vistos = 0; posicao < novo.length && vistos < antes; posicao++) vistos += contar(novo[posicao]);
    if (document.activeElement === this.campo) this.campo.setSelectionRange(posicao, posicao);
  }

  protected sair(): void {
    const tipo = this.mascara();
    if (!tipo) return;
    const pronto = completar(tipo, this.campo.value);
    if (pronto === this.campo.value) return;
    this.campo.value = pronto;
    this.campo.dispatchEvent(new Event('input', { bubbles: true })); // a tela fica com o mesmo texto do campo
  }

  /** O ponto do teclado numérico vale como vírgula. Colado, "12.50" também é decimal; "1.250" é milhar. */
  private comVirgula(e: InputEvent, tipo: Mascara): string {
    const v = this.campo.value;
    if (!['dinheiro', 'percentual', 'quantidade', 'fator'].includes(tipo)) return v;
    const cursor = this.campo.selectionStart ?? v.length;
    if (e.data === '.' && v[cursor - 1] === '.') return `${v.slice(0, cursor - 1)},${v.slice(cursor)}`;
    const digitando = e.inputType?.startsWith('delete') || e.data?.length === 1;
    return !digitando && /^\D*\d+\.\d{1,2}$/.test(v) ? v.replace('.', ',') : v;
  }
}

function contar(texto: string): number {
  return texto.replace(/[^\d,]/g, '').length;
}
