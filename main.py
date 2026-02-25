#!/usr/bin/env python3
"""
San Diego Vegetarian Sausage Grocery Finder
Usage: python main.py
"""

from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich import print as rprint

from find_stores import get_stores
from scrapers import check_all_chains


def main() -> None:
    console = Console()
    console.rule("[bold green]San Diego Vegetarian Sausage Finder[/bold green]")

    # --- Step 1: Discover grocery stores via Overpass API ---
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
        transient=True,
    ) as progress:
        task = progress.add_task("Querying OpenStreetMap for San Diego grocery stores...", total=None)
        stores, used_fallback = get_stores()
        progress.update(task, completed=True)

    if used_fallback:
        console.print("[yellow]⚠ Overpass API unavailable — using fallback store list.[/yellow]")
    else:
        console.print(f"[green]✓[/green] OpenStreetMap returned [bold]{len(stores)}[/bold] stores.")

    # Summarise chains
    chains_with_scraper = set()
    chains_found = set()
    from scrapers import CHAIN_SCRAPERS
    for store in stores:
        if store["chain"]:
            chains_found.add(store["chain"])
            if store["chain"] in CHAIN_SCRAPERS:
                chains_with_scraper.add(store["chain"])

    console.print(
        f"Identified [bold]{len(chains_found)}[/bold] chains; "
        f"[bold]{len(chains_with_scraper)}[/bold] have scrapers configured.\n"
    )

    # --- Step 2: Scrape each chain for vegetarian sausage ---
    console.print("[bold]Searching store websites for vegetarian sausage...[/bold]")
    products = check_all_chains(chains_with_scraper, console)

    console.print()

    # --- Step 3: Display results table ---
    if not products:
        console.print(
            "[yellow]No vegetarian sausage products found. "
            "Stores may have blocked the scraper or updated their selectors.[/yellow]"
        )
        return

    table = Table(
        title="Vegetarian Sausage Products in San Diego",
        show_header=True,
        header_style="bold magenta",
        show_lines=True,
    )
    table.add_column("Store Chain", style="cyan", no_wrap=True, min_width=14)
    table.add_column("Product", style="white", min_width=35)
    table.add_column("Price", style="green", no_wrap=True, min_width=8)

    for p in products:
        table.add_row(p["store"], p["name"], p["price"])

    console.print(table)
    console.print(
        f"\n[bold green]{len(products)}[/bold green] product(s) found across "
        f"[bold]{len({p['store'] for p in products})}[/bold] chain(s)."
    )


if __name__ == "__main__":
    main()
