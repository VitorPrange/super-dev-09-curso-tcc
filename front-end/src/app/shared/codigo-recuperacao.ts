import { Component, input, signal } from '@angular/core';
import { Icon } from './icon';

/** Mostra o código de recuperação uma única vez, com "Copiar" e "Imprimir". */
@Component({
  selector: 'app-codigo-recuperacao',
  imports: [Icon],
  template: `
<div class="col g12">
  <div class="alert warn"><app-icon name="alert" /><span><span class="strong">Anote este código agora.</span> É o único jeito de entrar se você esquecer a senha, e ele não aparece de novo. Guarde num papel junto com os documentos da loja.</span></div>
  <div class="codigo" aria-label="Código de recuperação">{{ codigo() }}</div>
  <div class="row">
    <button type="button" class="btn sm" (click)="copiar()"><app-icon name="files" [size]="15" />{{ copiado() ? 'Copiado' : 'Copiar' }}</button>
    <button type="button" class="btn sm" (click)="imprimir()"><app-icon name="printer" [size]="15" />Imprimir</button>
  </div>
  <span class="sr-only" role="status">{{ copiado() ? 'Código copiado' : '' }}</span>
</div>`,
  styles: `.codigo { font-family: ui-monospace, Consolas, monospace; font-size: 26px; letter-spacing: .08em; text-align: center;
    padding: 18px; border: 2px dashed var(--line-strong); border-radius: var(--r); background: var(--surface); color: var(--ink); user-select: all; }`,
})
export class CodigoRecuperacao {
  readonly codigo = input.required<string>();
  readonly copiado = signal(false);

  copiar(): void {
    navigator.clipboard?.writeText(this.codigo()).then(() => this.copiado.set(true));
  }

  imprimir(): void {
    const janela = window.open('', '_blank', 'width=480,height=320');
    if (!janela) return;
    const doc = janela.document;
    doc.title = 'PAM Agro — código de recuperação';
    const h = doc.createElement('h2');
    h.textContent = 'PAM Agro — código de recuperação da senha';
    const p = doc.createElement('p');
    p.textContent = this.codigo();
    p.style.cssText = 'font: 28px monospace; letter-spacing: .08em';
    doc.body.append(h, p);
    janela.print();
  }
}
