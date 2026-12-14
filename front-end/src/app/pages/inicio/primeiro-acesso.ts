import { Component, computed, input } from '@angular/core';
import { PassosPrimeiroAcesso } from '../../core/acompanhamento';
import { textoDecimal } from '../../core/mascaras';
import { RouterLink } from '@angular/router';
import { Icon } from '../../shared/icon';

/** X2 — Primeiro acesso (estado vazio que ocupa o lugar do Início). */
@Component({
  selector: 'app-primeiro-acesso',
  imports: [RouterLink, Icon],
  template: `
<div class="page">
  <div class="page-head"><div class="grow"><h1>Boas-vindas ao Pet Agro{{ nome() ? ', ' + nome() : '' }}.</h1><p>Quatro passos e sua loja está pronta para receber as notas.</p></div></div>
  <div class="split">
    <div class="card p24 g16">
      <div class="row sb"><h2>Comece por aqui</h2><span class="small mut">{{ feitos() }} de {{ lista().length }} concluído(s)</span></div>
      <div class="progress" role="progressbar" aria-label="Passos do primeiro acesso" [attr.aria-valuenow]="feitos()" aria-valuemin="0" [attr.aria-valuemax]="lista().length"><span [style.width.%]="feitos() / lista().length * 100"></span></div>
      @for (p of lista(); track p.titulo; let i = $index) {
        <div class="option" [class.on]="p.feito">
          @if (p.feito) { <span class="stepn done"><app-icon name="check" [size]="18" [stroke]="2.4" /></span> } @else { <span class="stepn">{{ i + 1 }}</span> }
          <div class="grow col g4"><h3>{{ p.titulo }}</h3><p class="mut">{{ p.texto }}</p></div>
          @if (p.feito) { <span class="badge">Feito</span> }
          <a class="btn sm" [class.primary]="!p.feito && p === proximo()" [routerLink]="p.link">{{ p.feito ? 'Rever' : p.acao }}</a>
        </div>
      }
    </div>
    <div class="col g20">
      <div class="card p24">
        <h2>Como o Pet Agro funciona</h2>
        @for (p of comoFunciona; track p[0]; let i = $index) {
          <div class="row top"><span class="badge sm" style="width:25px;justify-content:center">{{ i + 1 }}</span><div class="col g4"><span class="strong">{{ p[0] }}</span><span class="small mut">{{ p[1] }}</span></div></div>
        }
      </div>
      <div class="card tint"><div class="row g8"><app-icon name="info" class="acc" /><h3>Ainda sem dados</h3></div><p class="small mut">Os cartões de produtos, notas e estoque aparecem aqui assim que a primeira nota for importada.</p></div>
    </div>
  </div>
</div>`,
  styles: `.stepn { width: 40px; height: 40px; border-radius: var(--r); background: var(--accent-soft); color: var(--accent); display: inline-flex; align-items: center; justify-content: center; font-family: var(--font-display); font-weight: 600; font-size: 20px; flex: none; } .stepn.done { background: var(--accent); color: var(--surface); }`,
})
export class PrimeiroAcesso {
  readonly nome = input('');
  readonly passos = input<PassosPrimeiroAcesso>({ loja: false, margem: false, categorias: false, nota: false });
  readonly margem = input<number | string>(30);

  readonly lista = computed(() => {
    const p = this.passos();
    const m = Number(this.margem());
    return [
      { titulo: 'Dados da loja', texto: 'Nome, CNPJ, telefone e endereço. O CNPJ confere se as notas importadas são mesmo para a sua loja.', feito: p.loja, link: '/configuracoes/loja', acao: 'Preencher' },
      { titulo: 'Defina sua margem', texto: `Quanto o Pet Agro acrescenta sobre o custo para sugerir o preço. Hoje: ${textoDecimal(m)}% → R$ 80,00 vira R$ ${(80 * (1 + m / 100)).toFixed(2).replace('.', ',')}.`, feito: p.margem, link: '/configuracoes/precos', acao: 'Definir margem' },
      { titulo: 'Crie suas categorias', texto: 'Rações, Sementes, Pet… Todo produto novo pede uma categoria.', feito: p.categorias, link: '/configuracoes/categorias', acao: 'Criar categorias' },
      { titulo: 'Importe sua primeira nota', texto: 'Envie o XML de uma NF-e de entrada. O Pet Agro separa os itens e compara com o catálogo.', feito: p.nota, link: '/notas/importar', acao: 'Importar XML' },
    ];
  });
  readonly feitos = computed(() => this.lista().filter((p) => p.feito).length);
  readonly proximo = computed(() => this.lista().find((p) => !p.feito));
  readonly comoFunciona = [
    ['A nota chega', 'Por XML ou pela SEFAZ.'],
    ['Você entende os itens', 'Novos, preços alterados e sem mudança.'],
    ['Você decide', 'Nada é aplicado sem confirmação.'],
    ['Atualiza as etiquetas', 'O sistema lista o que trocar na loja.'],
  ];
}
