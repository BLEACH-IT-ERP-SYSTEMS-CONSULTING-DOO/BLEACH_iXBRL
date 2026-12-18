# BLEACH iXBRL

**Dimitrije Vasov** · **BLEACH IT ERP SYSTEMS CONSULTING**

Windows aplikacija, lokalni web interfejs i Python CLI za pretvaranje finansijskih tabela u Inline XBRL. Arelle 2.49.0 je ugrađen u Windows izdanje. Interfejs je na srpskom i engleskom, sa svetlom i tamnom temom.

## Preuzimanje i pokretanje

**Za korišćenje aplikacije** otvori [Windows pakete na GitHub Actions](https://github.com/BLEACH-IT-ERP-SYSTEMS-CONSULTING-DOO/BLEACH_iXBRL/actions/workflows/windows.yml), izaberi uspešno pokretanje sa grane `main` i preuzmi artefakt `BLEACH-iXBRL-Windows`. Za preuzimanje artefakta prijavi se na GitHub.

**Za izradu iz izvornog koda** izaberi **Code → Download ZIP** na željenoj grani i raspakuj ceo folder na Windowsu. Na primer, koristi `C:\Projects\BLEACH_iXBRL`. Komanda radi i bez instaliranog Gita.

1. Instaliraj [NSIS 3](https://nsis.sourceforge.io/Download) i Python 3.11 x64 sa Windows launcherom. Ako već imaš `uv`, skripta preko njega priprema Python 3.11.
2. Dvaput klikni na **Build-Windows.bat** u korenu projekta. Potreban je internet za zavisnosti i prvo preuzimanje IFRS šema.
3. Posle uspešnih testova pokreni `installer\BLEACHiXBRL-1.1.0-Setup.exe`. Za pokretanje bez instalacije koristi `dist\windows\BLEACHiXBRL.exe`.

Skripta koristi zaseban folder `.venv-build`. Za automatizovanu izradu pokreni `.\Build-Windows.bat --no-pause`. Pored instalera nastaje datoteka `.exe.sha256`. Za proveru preuzete datoteke uporedi vrednost iz nje sa rezultatom `Get-FileHash .\BLEACHiXBRL-1.1.0-Setup.exe` u PowerShell-u.

![Svetla tema](docs/light.png)

<details>
<summary>Tamna tema</summary>

![Tamna tema](docs/dark.png)

</details>

## Instalacija i prva provera

1. Raspakuj preuzeti paket ili otvori lokalni folder `installer` i pokreni `BLEACHiXBRL-1.1.0-Setup.exe`.
2. Instalacija se obavlja za trenutnog korisnika na 64-bitnom Windowsu. NSIS pre kopiranja proverava konverziju i pokreće Arelle nad ispravnim i namerno neispravnim dokumentom. Za to nisu potrebni Python ni internet.
3. Otvori **BLEACH iXBRL** iz Start menija. WebView2 prikazuje nativni prozor. Ako nije dostupan, aplikacija koristi podrazumevani pregledač i ikonu u sistemskoj traci.
4. Izaberi **Učitaj primer** i **Konvertuj u iXBRL**. Očekivani rezultat za `bilans_2025.xlsx` je 19 stavki, dva konteksta i jedna valuta. Pregledaj izveštaj i preuzmi XHTML ili ZIP.
5. U **Validacija** možeš ponovo proveriti izvezeni XHTML. Kartica **Primeri** nudi osam pojedinačnih primera za učitavanje ili preuzimanje.

Prva provera stvarnog IFRS izveštaja preuzima četiri javna fajla taksonomije. Program proverava njihove SHA-256 vrednosti i kešira ih za naredne provere. Ulazni izveštaji se obrađuju lokalno. Ako mreža nije dostupna i keš nije popunjen, Arelle prijavljuje grešku. Opcija **Samo struktura** je zasebna provera XML-a.

## Priprema podataka

- **Ručno mapiranje** koristi Excel šablon. List `mapping` ima kolone `sheet, cell, concept, context, unit, decimals, scale, sign, format`. Definicije perioda i jedinica su na listovima `contexts` i `units`. Uneti identifikator zamenjuje identifikator u tabeli. Ako tabela ima datume, oni imaju prednost nad godinom iz obrasca.
- **Automatsko mapiranje** koristi kolone `Account Code`, `Account Name`, `Current Year` i opciono `Previous Year`. Podržani su i listovi Company Info, Taxonomy Mapping i Notes. Ugrađeni nazivi na engleskom ciljaju IFRS. Nepoznate stavke i sabiranje više redova sa istim konceptom u istom listu zahtevaju pregled upozorenja.
- **Vrednosti** se čitaju iz sačuvanih rezultata. Pre uvoza preračunaj formule u programu za tabele. Makroi se ne izvršavaju. CSV i TSV koristi u UTF-8 kodiranju. Primeri pokazuju zapise `1.234,56` i `1,234.56`. Jedan separator označava decimalni znak. Znak minus se upisuje jednom, u atribut `sign`.
- **Skala** menja vrednost. Iznos 5 uz `scale=3` znači 5.000. Atribut `decimals=-3` označava preciznost u hiljadama. Šablon za unos punih iznosa ima skalu nula.
- **Preuzimanje** je dostupno jedan sat. Ulazni fajlovi se uklanjaju posle obrade. Istekli rezultati se čiste pri pokretanju desktop aplikacije i novoj konverziji. Podaci za rad su u `%LOCALAPPDATA%\BLEACHiXBRL` u folderima `jobs`, `schemas` i `webview`. Greške pokretanja su u `app.log`. Deinstalacija ostavlja korisničke podatke.

## Obuhvat validacije

Arelle proverava Inline XBRL i XBRL 2.1 prema izabranoj osnovnoj šemi. ESEF, IFRS i SBS koriste [IFRS 2024](https://xbrl.ifrs.org/taxonomy/2024-03-27/full_ifrs/full_ifrs-cor_2024-03-27.xsd). US GAAP koristi [FASB 2024](https://xbrl.fasb.org/us-gaap/2024/elts/us-gaap-2024.xsd), a HMRC [FRC Core 2024](https://xbrl.frc.org.uk/fr/2024-01-01/core/frc-core-2024-01-01.xsd). Za poslednja dva profila potrebni su internet i ručno mapirani koncepti odgovarajuće taksonomije. Za samostalnu Arelle proveru podržane su samo navedene šeme.

**Ograničenja** · ZIP je radna arhiva. Ovaj alat ne potvrđuje usaglašenost za predaju regulatoru. Nisu obuhvaćeni pravila pojedinačnih regulatora, validacija LEI registra, ekstenzije emitenta, sidrenje, dimenzionalno mapiranje i verifikacija poslovne tačnosti. Zamenite probni identifikator i proverite koncepte, periode, jedinice i skalu pre upotrebe. Instalacioni paket nije digitalno potpisan.

## Razvoj

Koristi Python 3.11 x64. Za Windows paket potreban je i NSIS 3 sa Modern UI 2.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python desktop.py
```

Samo za web i CLI dovoljan je `requirements.txt`. Pokreni `python -m webapp.app` i otvori [lokalni interfejs](http://127.0.0.1:5577). Server je namenjen radu na lokalnom računaru.

```powershell
python cli.py mapping-template output/template.xlsx
python cli.py taxonomies
python cli.py convert examples/bilans_2025.xlsx -o output/report.xhtml --validate --package
python cli.py validate output/report.xhtml --taxonomy ifrs
python cli.py package output/report.xhtml --lei 529900T8BM49AURSDO55 -o output/archive.zip
```

### QA i pakovanje

| Provera | Komanda |
| --- | --- |
| Generisanje sintetičkih tabela | `python scripts/generate_examples.py` |
| Provere bez mreže | `python -m pytest -m "not integration"` |
| Svi testovi sa stvarnim Arelle proverama | `python -m pytest -q` |
| Stil i format | `python -m ruff check .` i `python -m ruff format --check .` |
| Edge bez korisničkog profila | `python -m pip install playwright==1.66.0` pa `python scripts/test_ui.py` |
| Priprema okruženja i kompletna izrada | `.\Build-Windows.bat --no-pause` |
| Testovi, PyInstaller, provera EXE i NSIS u aktivnom okruženju | `.\packaging\build_all.bat` |
| Provera na čistom Windows profilu | `.\scripts\test_installer.ps1` |

Šest fajlova `accounts.*` sadrži isti skup podataka u XLSX, XLSM bez VBA koda, XLS, ODS, CSV i TSV formatu. Svaki daje osam stavki u četiri konteksta. Prihod tekuće godine je 1.250,00 EUR, trošak −800,25 EUR, rezultat 449,75 EUR. `concepts.xlsx` pokriva 62 naziva i 52 jedinstvena koncepta kroz dve godine, ukupno 104 stavke. QA proverava i originalni bilans i šablon generisan iz aplikacije.

Izlazne datoteke su u `dist/windows` i `installer`. Test instalera proverava instalaciju, svih osam konverzija, ponovnu instalaciju i deinstalaciju. Prekida se ako korisnik već ima instaliranu aplikaciju. Moguće je posebno pokrenuti `BLEACHiXBRL.exe --self-test` ili `--check-examples` i proveriti izlazni kod.

### Organizacija koda

- `bleach_ixbrl/` sadrži čitače tabela, mapiranje, kontekste, prikaz brojeva, validaciju i pakovanje.
- `templates/` sadrži šablon izlaznog XHTML-a. `webapp/` sadrži Flask rute i interfejs.
- `desktop.py` pokreće lokalni server i prozor. `cli.py` koristi isti konverter.
- `examples/`, `tests/` i `scripts/` sadrže primere i QA. `packaging/` sadrži izradu Windows paketa.

[Licenca aplikacije](LICENSE.txt) · [Arelle Python API](https://arelle.readthedocs.io/en/2.48.0/apidocs/arelle/arelle.api.Session.html) · Licence uključenih biblioteka nalaze se u instaliranom fajlu `THIRD_PARTY.txt`.
