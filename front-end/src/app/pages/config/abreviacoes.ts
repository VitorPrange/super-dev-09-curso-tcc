import { Component, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { mensagemDeErro } from '../../core/api';
import { Abreviacao, AbreviacoesService } from '../../core/abreviacoes';
import { Icon } from '../../shared/icon';
import { ConfigNav } from './config-nav';

/** Abreviações que o Pet Agro aprendeu com os nomes corrigidos, usadas no cadastro rápido da nota. */
@Component({
  selector: 'app-cfg-abreviacoes',
  imports: [Icon, ConfigNav],
  styles: `.link { background: none; border: 0; font: inherit; cursor: pointer; padding: 0; }`,
  template: `
<div class="page">
  <div class="page-head"><div class="grow"><h1>Abreviações</h1><p>Como os fornecedores abreviam e como a loja escreve. Usadas para sugerir o nome de produtos novos.</p></div></div>
  <div class="cfg">
    <app-config-nav />
    <div class="cfg-body">
      @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
      <div class="card p24">
        <div class="alert"><app-icon name="info" /><span>O Pet Agro aprende sozinho: quando você cadastra "WHI SACHE AD ATUM" como "WHISKAS SACHE ADULTO ATUM" (ou renomeia o produto depois), ele guarda WHI → WHISKAS e AD → ADULTO. Apagar uma abreviação não muda nenhum produto.</span></div>
        <form class="row" (submit)="$event.preventDefault(); ensinar(curta, longa)">
          <label class="input grow"><span class="sr-only">Abreviação</span><input #curta maxlength="20" placeholder="Abreviação (ex.: FILH)" style="text-transform:uppercase" /></label>
          <label class="input grow"><span class="sr-only">Palavra completa</span><input #longa maxlength="60" placeholder="Palavra completa (ex.: FILHOTE)" style="text-transform:uppercase" /></label>
          <button type="submit" class="btn primary sm"><app-icon name="plus" [size]="15" />Ensinar</button>
        </form>
        <table class="table">
          <thead><tr><th>Na nota</th><th>Vira</th><th class="r">Vezes</th><th class="r"><span class="sr-only">Ações</span></th></tr></thead>
          <tbody>
            @for (a of lista.value() ?? []; track a.id) {
              <tr>
                <td class="strong mono">{{ a.curta }}</td>
                <td>{{ a.longa }}</td>
                <td class="r">{{ a.vezes }}</td>
                <td class="r"><button type="button" class="small red link" (click)="apagar(a)">Apagar</button></td>
              </tr>
            } @empty {
              @if (lista.isLoading()) { <tr><td colspan="4" class="mut">Carregando…</td></tr> }
              @else { <tr><td colspan="4" class="mut">Nenhuma ainda. Corrija o nome de um produto novo no cadastro rápido e ela aparece aqui.</td></tr> }
            }
          </tbody>
        </table>
      </div>
    </div>
  </div>
</div>`,
})
export class CfgAbreviacoes {
  private readonly api = inject(AbreviacoesService);
  readonly lista = rxResource({ stream: () => this.api.listar() });
  readonly erro = signal<string | null>(null);

  ensinar(curta: HTMLInputElement, longa: HTMLInputElement): void {
    if (!curta.value.trim() || !longa.value.trim()) {
      this.erro.set('Preencha a abreviação e a palavra completa.');
      return;
    }
    this.api.ensinar(curta.value.trim().toUpperCase(), longa.value.trim().toUpperCase()).subscribe({
      next: () => {
        curta.value = '';
        longa.value = '';
        this.erro.set(null);
        this.lista.reload();
        curta.focus();
      },
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }

  apagar(a: Abreviacao): void {
    this.api.apagar(a.id).subscribe({
      next: () => this.lista.reload(),
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }
}
