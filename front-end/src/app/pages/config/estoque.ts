import { Component, effect, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { mensagemDeErro } from '../../core/api';
import { ModoEntrada } from '../../core/notas';
import { ConfigEstoque, DocumentoVenda, EstoqueService, NOME_DOCUMENTO } from '../../core/vendas';
import { Icon } from '../../shared/icon';
import { CampoMascara } from '../../shared/mascara';
import { ConfigNav } from './config-nav';

const MODOS: { valor: ModoEntrada; nome: string; texto: string; recomendado?: boolean }[] = [
  { valor: 'AUTOMATICA', nome: 'Automática', texto: 'Ao confirmar a nota, a quantidade de cada item cadastrado ou vinculado entra no estoque. Bom se você só confirma depois de conferir a mercadoria. Se algo vier faltando, o estoque fica acima do real até um ajuste.' },
  { valor: 'POR_ITEM', nome: 'Por item', recomendado: true, texto: 'A revisão da nota ganha o bloco "Entrada no estoque", com interruptor e quantidade editável por item. Mais cliques, mais controle (ex.: algo chegou incompleto).' },
  { valor: 'MANUAL', nome: 'Manual', texto: 'A nota não mexe no estoque; a entrada é feita depois, pelo Ajuste de estoque. O estoque pode ficar desatualizado por dias.' },
];

const DOCUMENTOS: { valor: DocumentoVenda; texto: string }[] = [
  { valor: 'NFCE', texto: 'Venda de balcão para o consumidor.' },
  { valor: 'NFE', texto: 'Nota completa, com os dados do cliente.' },
];

/** C4 — Estoque e vendas (documento da venda, modo de entrada pela nota, saldo negativo, mínimo padrão, forma de pagamento). */
@Component({
  selector: 'app-cfg-estoque',
  imports: [ConfigNav, Icon, CampoMascara],
  template: `
<div class="page">
  <div class="page-head"><div class="grow"><h1>Estoque e vendas</h1><p>Como a nota entra no estoque e o que a venda pode fazer com o saldo.</p></div></div>
  <div class="cfg">
    <app-config-nav />
    @if (form(); as f) {
    <div class="cfg-body">
      @if (mensagem(); as m) { <div class="alert ok" role="status"><app-icon name="check-circle" /><span>{{ m }}</span></div> }
      @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
      <div class="card p24" role="radiogroup" aria-labelledby="titulo-documento">
        <h2 id="titulo-documento">Documento da venda</h2>
        <p class="small mut">O tipo que fica marcado nas próximas vendas. As vendas já feitas não mudam.</p>
        <div class="grid-2">
          @for (d of documentos; track d.valor) {
            <button type="button" class="option" role="radio" [class.on]="f.documento_venda === d.valor" [attr.aria-checked]="f.documento_venda === d.valor" (click)="mudar({ documento_venda: d.valor })">
              <span class="radio" [class.on]="f.documento_venda === d.valor"></span>
              <span class="col g4" style="text-align:left"><span class="strong">{{ nomeDocumento[d.valor] }}</span><span class="small mut">{{ d.texto }}</span></span>
            </button>
          }
        </div>
        <div class="alert"><app-icon name="info" /><span>Por enquanto o sistema só marca o tipo na venda. A nota ainda não é enviada para a SEFAZ.</span></div>
      </div>
      <div class="card p24" role="radiogroup" aria-labelledby="titulo-modo">
        <h2 id="titulo-modo">Entrada de estoque pela nota</h2>
        <p class="small mut">O que acontece com as quantidades quando você confirma uma nota.</p>
        @for (m of modos; track m.valor) {
          <button type="button" class="option" role="radio" [class.on]="f.modo_entrada_estoque === m.valor" [attr.aria-checked]="f.modo_entrada_estoque === m.valor" (click)="mudar({ modo_entrada_estoque: m.valor })">
            <span class="radio" [class.on]="f.modo_entrada_estoque === m.valor"></span>
            <span class="col g4" style="text-align:left"><span class="strong">{{ m.nome }} @if (m.recomendado) { <span class="badge sm">Recomendado</span> }</span><span class="small mut">{{ m.texto }}</span></span>
          </button>
        }
        <p class="small mut">Em todos os modos: quantidade que entra = quantidade da nota × fator de conversão. A entrada não altera preço.</p>
      </div>
      <div class="card p24">
        <h2>Vendas e saldo</h2>
        <label class="setting"><span class="grow"><span class="strong">Permitir saldo negativo</span><p>Desligado: na venda rápida, produto sem saldo suficiente é bloqueado.</p></span>
          <input type="checkbox" class="switch" [checked]="f.permitir_saldo_negativo" (change)="mudar({ permitir_saldo_negativo: $any($event.target).checked })" /></label>
        <label class="setting"><span class="grow"><span class="strong">Pedir forma de pagamento ao confirmar a saída</span><p>Ligado: a venda só é confirmada depois de escolher Dinheiro, Pix, débito, crédito ou outro, e o total inteiro fica registrado nessa forma. Desligado: a venda é registrada sem forma de pagamento.</p></span>
          <input type="checkbox" class="switch" [checked]="f.pedir_forma_pagamento" (change)="mudar({ pedir_forma_pagamento: $any($event.target).checked })" /></label>
        <label class="setting"><span class="grow"><span class="strong">Quantidades só em números inteiros</span><p>Ligado: venda rápida, saída manual e ajuste aceitam só 1, 2, 3… (sem 1,5). Produtos vendidos a granel (kg, g, litro, ml, metro) continuam aceitando decimais. Desligado: aceita até 3 casas decimais em tudo.</p></span>
          <input type="checkbox" class="switch" [checked]="f.quantidade_inteira" (change)="mudar({ quantidade_inteira: $any($event.target).checked })" /></label>
        <div class="setting"><div class="grow"><label class="strong" for="min-padrao">Estoque mínimo padrão para produtos novos</label><p>"Baixo estoque" = saldo menor ou igual ao mínimo.</p></div>
          <div class="input" style="width:110px"><input id="min-padrao" mascara="quantidade" inputmode="decimal" [numero]="f.estoque_minimo_padrao" (input)="mudar({ estoque_minimo_padrao: +$any($event.target).value.replace(',', '.') || 0 })" /><span class="suf">un.</span></div></div>
        <!-- PLACEHOLDER: "Som ao ler um código" (P3) não foi feito -->
      </div>
      <div class="save-bar"><button type="button" class="btn" [disabled]="!alterado()" (click)="descartar()">Descartar</button>
        <button type="button" class="btn primary" [disabled]="!alterado() || salvando()" (click)="salvar()">Salvar alterações</button></div>
    </div>
    }
  </div>
</div>`,
})
export class CfgEstoque {
  private readonly api = inject(EstoqueService);
  protected readonly modos = MODOS;
  protected readonly documentos = DOCUMENTOS;
  protected readonly nomeDocumento = NOME_DOCUMENTO;
  readonly atual = rxResource({ stream: () => this.api.config() });
  readonly form = signal<ConfigEstoque | null>(null);
  readonly alterado = signal(false);
  readonly salvando = signal(false);
  readonly erro = signal<string | null>(null);
  readonly mensagem = signal<string | null>(null);

  constructor() {
    effect(() => {
      const c = this.atual.value();
      if (c) this.form.set({ ...c });
    });
  }

  mudar(parcial: Partial<ConfigEstoque>): void {
    this.form.update((f) => (f ? { ...f, ...parcial } : f));
    this.alterado.set(true);
    this.mensagem.set(null);
  }

  descartar(): void {
    const c = this.atual.value();
    if (c) this.form.set({ ...c });
    this.alterado.set(false);
  }

  salvar(): void {
    const f = this.form();
    if (!f) return;
    this.salvando.set(true);
    this.erro.set(null);
    this.api.salvarConfig(f).subscribe({
      next: (c) => {
        this.salvando.set(false);
        this.alterado.set(false);
        this.atual.set(c);
        this.mensagem.set('Configurações salvas.');
      },
      error: (e) => {
        this.salvando.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}
