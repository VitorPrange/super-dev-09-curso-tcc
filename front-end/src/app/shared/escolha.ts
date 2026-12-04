import { Component, ElementRef, computed, contentChildren, input, model, signal, viewChild } from '@angular/core';
import { Icon } from './icon';

export type ValorOpcao = string | number | null;

/** Uma opção de `<app-escolha>`. Não desenha nada: a lista lê `valor` e `rotulo`. */
@Component({ selector: 'app-opcao', template: '' })
export class Opcao {
  readonly valor = input.required<ValorOpcao>();
  readonly rotulo = input.required<string>();
}

let proximoId = 0;

/**
 * Lista de escolha no estilo do PAM (no lugar do <select>, cuja lista aberta o navegador desenha sem estilo).
 * Uso:
 *   <app-escolha rotulo="Tipo" [valor]="tipo()" (valorChange)="tipo.set($any($event))">
 *     <app-opcao valor="" rotulo="Tipo: todos" />
 *     @for (t of tipos; track t) { <app-opcao [valor]="t" [rotulo]="nome[t]" /> }
 *   </app-escolha>
 * Teclado: Enter, Espaço ou setas abrem; setas, Home/End e a primeira letra andam; Enter escolhe; Esc fecha.
 * `idCampo` liga um <label for> de fora; sem label visível, `rotulo` vira o nome acessível.
 */
@Component({
  selector: 'app-escolha',
  imports: [Icon],
  host: {
    '[class.compacto]': 'compacto()',
    '(document:pointerdown)': 'cliqueFora($event)',
    '(window:resize)': 'fechar(false)',
    '(window:scroll)': 'aoRolar($event)',
  },
  template: `
    <button #gatilho type="button" class="input campo" [id]="idCampo() ?? null" [disabled]="desativado()"
      aria-haspopup="listbox" [attr.aria-expanded]="aberta()" [attr.aria-controls]="idLista"
      [attr.aria-label]="idCampo() ? null : rotulo()" (click)="alternar()" (keydown)="teclaFechada($event)">
      <span class="texto" [class.mut]="!selecionada()">{{ selecionada()?.rotulo() ?? placeholder() }}</span>
      <app-icon name="chevron-down" [size]="16" class="seta" />
    </button>
    @if (aberta()) {
      <ul #lista class="lista" role="listbox" tabindex="-1" [id]="idLista" [attr.aria-label]="rotulo()"
        [attr.aria-activedescendant]="idLista + '-' + ativa()" [style.top.px]="pos().top" [style.bottom.px]="pos().bottom"
        [style.left.px]="pos().left" [style.min-width.px]="pos().largura" [style.max-height.px]="pos().altura"
        (keydown)="teclaAberta($event)" (blur)="fechar(false)">
        @for (o of opcoes(); track $index; let i = $index) {
          <li role="option" [id]="idLista + '-' + i" [attr.aria-selected]="o === selecionada()" [class.ativa]="i === ativa()"
            (pointerdown)="$event.preventDefault()" (click)="escolher(i)" (pointermove)="ativa.set(i)">
            <span class="grow">{{ o.rotulo() }}</span>
            @if (o === selecionada()) { <app-icon name="check" [size]="15" [stroke]="2.2" /> }
          </li>
        }
      </ul>
    }
  `,
  styles: `
    :host { display: block; min-width: 0; }
    .campo { width: 100%; cursor: pointer; font: inherit; text-align: left; padding-right: 10px; }
    .campo:disabled { cursor: not-allowed; opacity: .6; }
    :host(.white) .campo { background: var(--surface); }
    :host(.compacto) .campo { height: 36px; padding-left: 10px; }
    .texto { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .seta { color: var(--muted); flex: none; transition: transform .12s; }
    [aria-expanded='true'] .seta { transform: rotate(180deg); }
    [aria-expanded='true'].campo { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-ring); }
    .lista {
      position: fixed; z-index: 70; margin: 0; padding: 6px; list-style: none; overflow-y: auto;
      background: var(--surface); border: 1px solid var(--line); border-radius: var(--r-card); box-shadow: var(--shadow);
      font-size: 14px; outline: none;
    }
    li { display: flex; align-items: center; gap: 10px; padding: 8px 10px; border-radius: var(--r); cursor: pointer; white-space: nowrap; }
    li.ativa { background: var(--field); }
    li[aria-selected='true'] { color: var(--accent); font-weight: 600; }
  `,
})
export class Escolha {
  readonly valor = model<ValorOpcao | undefined>();
  readonly rotulo = input('');
  readonly placeholder = input('Escolha…');
  readonly idCampo = input<string>();
  readonly desativado = input(false);
  /** Altura de 36px, para dentro de tabela. */
  readonly compacto = input(false);

  protected readonly opcoes = contentChildren(Opcao);
  protected readonly idLista = `escolha-${++proximoId}`;
  protected readonly aberta = signal(false);
  protected readonly ativa = signal(0);
  protected readonly pos = signal({ top: null as number | null, bottom: null as number | null, left: 0, largura: 0, altura: 280 });

  private readonly gatilho = viewChild.required<ElementRef<HTMLButtonElement>>('gatilho');
  private readonly lista = viewChild<ElementRef<HTMLUListElement>>('lista');

  /** Compara como texto, como o <select> fazia (o valor 3 e o "3" da URL são a mesma opção). */
  protected readonly selecionada = computed(() => {
    const v = this.valor();
    return this.opcoes().find((o) => String(o.valor() ?? '') === String(v ?? '')) ?? null;
  });

  alternar(): void {
    if (this.aberta()) this.fechar(true);
    else this.abrir();
  }

  private abrir(): void {
    const r = this.gatilho().nativeElement.getBoundingClientRect();
    const abaixo = window.innerHeight - r.bottom - 8;
    const acima = r.top - 8;
    const paraCima = abaixo < 200 && acima > abaixo;
    this.pos.set({
      top: paraCima ? null : r.bottom + 4,
      bottom: paraCima ? window.innerHeight - r.top + 4 : null,
      left: r.left,
      largura: r.width,
      altura: Math.min(320, Math.max(120, paraCima ? acima : abaixo)),
    });
    const i = this.opcoes().indexOf(this.selecionada()!);
    this.ativa.set(Math.max(0, i));
    this.aberta.set(true);
    setTimeout(() => {
      this.lista()?.nativeElement.focus();
      this.rolarAteAtiva();
    });
  }

  fechar(devolverFoco: boolean): void {
    if (!this.aberta()) return;
    this.aberta.set(false);
    if (devolverFoco) this.gatilho().nativeElement.focus();
  }

  escolher(i: number): void {
    const o = this.opcoes()[i];
    if (o) this.valor.set(o.valor());
    this.fechar(true);
  }

  teclaFechada(e: KeyboardEvent): void {
    if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(e.key) && !this.aberta()) {
      e.preventDefault();
      this.abrir();
    }
  }

  teclaAberta(e: KeyboardEvent): void {
    const n = this.opcoes().length;
    const mover = (i: number) => { e.preventDefault(); this.ativa.set(Math.min(n - 1, Math.max(0, i))); this.rolarAteAtiva(); };
    switch (e.key) {
      case 'ArrowDown': return mover(this.ativa() + 1);
      case 'ArrowUp': return mover(this.ativa() - 1);
      case 'Home': return mover(0);
      case 'End': return mover(n - 1);
      case 'PageDown': return mover(this.ativa() + 8);
      case 'PageUp': return mover(this.ativa() - 8);
      case 'Enter': case ' ': e.preventDefault(); return this.escolher(this.ativa());
      case 'Escape': e.preventDefault(); return this.fechar(true);
      case 'Tab': return this.fechar(false);
      default:
        if (e.key.length === 1) {
          const letra = e.key.toLocaleLowerCase('pt-BR');
          const ops = this.opcoes();
          for (let k = 1; k <= n; k++) {
            const i = (this.ativa() + k) % n;
            if (ops[i].rotulo().toLocaleLowerCase('pt-BR').startsWith(letra)) return mover(i);
          }
        }
    }
  }

  cliqueFora(e: PointerEvent): void {
    if (!this.aberta()) return;
    const alvo = e.target as Node;
    if (this.gatilho().nativeElement.contains(alvo) || this.lista()?.nativeElement.contains(alvo)) return;
    this.fechar(false);
  }

  /** A lista é fixa na tela: se a página rolar, ela fecharia descolada do campo. Rolar dentro dela pode. */
  aoRolar(e: Event): void {
    if (this.aberta() && !this.lista()?.nativeElement.contains(e.target as Node)) this.fechar(false);
  }

  private rolarAteAtiva(): void {
    document.getElementById(`${this.idLista}-${this.ativa()}`)?.scrollIntoView({ block: 'nearest' });
  }
}
