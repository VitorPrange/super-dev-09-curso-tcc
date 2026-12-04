import { DatePipe } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { reais } from '../../core/api';
import { FornecedoresService, formatarCnpj } from '../../core/financeiro';
import { numeroNota } from '../../core/notas';
import { Icon } from '../../shared/icon';
import { AbasEstoque } from '../estoque/abas';

/** S1 — Fornecedores (criados automaticamente na primeira nota de cada emitente). */
@Component({
  selector: 'app-fornecedores',
  imports: [RouterLink, Icon, DatePipe, AbasEstoque],
  template: `
<div class="page">
  <div class="page-head"><div class="grow"><h1>Fornecedores</h1><p>Criados automaticamente na primeira nota de cada emitente. O apelido é editável.</p></div></div>
  <app-abas-estoque atual="fornecedores" />
  <div class="card">
    <label class="input white search"><app-icon name="search" class="mut" /><span class="sr-only">Buscar fornecedor</span>
      <input placeholder="Buscar por nome, apelido ou CNPJ" [value]="busca()" (input)="busca.set($any($event.target).value)" /></label>
    <table class="table">
      <thead><tr><th>Fornecedor</th><th>CNPJ</th><th class="r">Produtos vinculados</th><th>Última nota</th><th class="r">Contas em aberto</th></tr></thead>
      <tbody>
        @for (f of lista.value()?.itens ?? []; track f.id) {
          <tr>
            <td><a [routerLink]="['/fornecedores', f.id]"><div class="strong">{{ f.apelido || f.nome }}</div>@if (f.apelido) { <div class="small mut">{{ f.nome }}</div> }</a></td>
            <td class="mono small">{{ cnpj(f.cnpj) }}</td>
            <td class="r">{{ f.produtos_vinculados }}</td>
            <td>@if (f.ultima_nota_id) { <a [routerLink]="['/notas', f.ultima_nota_id]">NF-e {{ numeroNota(f.ultima_nota_numero) }}</a> · {{ f.ultima_nota_em | date: 'dd/MM' }} } @else { — }</td>
            <td class="r">{{ f.contas_abertas ? reais(f.contas_abertas) : '—' }}</td>
          </tr>
        } @empty {
          @if (!lista.isLoading()) {
            <tr><td colspan="5"><div class="empty"><span class="ico"><app-icon name="truck" [size]="30" /></span><h3>{{ busca().trim() ? 'Nenhum fornecedor encontrado' : 'Nenhum fornecedor ainda' }}</h3><p>Eles aparecem sozinhos quando você importa a primeira nota de cada um.</p></div></td></tr>
          } @else { <tr><td colspan="5" class="mut">Carregando…</td></tr> }
        }
      </tbody>
    </table>
  </div>
</div>`,
})
export class Fornecedores {
  private readonly api = inject(FornecedoresService);
  protected readonly reais = reais;
  protected readonly cnpj = formatarCnpj;
  protected readonly numeroNota = numeroNota;
  readonly busca = signal('');
  readonly lista = rxResource({ params: () => this.busca().trim(), stream: ({ params }) => this.api.listar(params) });
}
