"""Texts on the display and in notifications."""

from typing import Final

LANGUAGES: Final = {"en": "English", "pt": "Português"}

TEXTS: Final[dict[str, dict[str, str]]] = {
    "en": {
        "start": "Start cooking", "next_step": "Next step", "finish": "Finish", "all_recipes": "All recipes",
        "step": "Step", "again": "Start again", "again_sure": "Tap again to start over",
        "ingredients": "Ingredients", "steps": "Steps", "recipes": "Recipes", "edit": "Edit", "done": "Done",
        "open": "Open", "new": "New", "next": "Next", "all_done": "All done", "back_to": "Back to",
        "stop": "Stop?", "sure": "Sure?", "time_up": "Done", "ready": "Ready", "today": "Today",
        "yesterday": "Yesterday", "started": "Started", "web_page": "Web page:",
        "not_scaled": "Times not scaled", "not_scaled_long": "Times and pan sizes are not scaled",
        "gone": "That recipe is gone. Share it again.", "none_yet": "No recipes yet. Share one from your phone.",
        "list_failed": "The recipe list could not be loaded.",
        "notice": "Recipe",
        "blocked": "This site blocks Home Assistant. Open the recipe, select its text and share that instead.",
        "unreadable": "Home Assistant could not read this page. Open the recipe, select its text and share that instead.",
        "no_recipe": "There is no recipe on this page.",
        "ai_failed": "The AI could not read this recipe. Try sharing it again.",
        "as_on_site": "The AI is not available, so the recipe is shown as it is on the site.",
        "no_display": "The recipe is saved, but the display did not open it.",
    },
    "pt": {
        "start": "Começar", "next_step": "Próximo passo", "finish": "Terminar", "all_recipes": "Receitas",
        "step": "Passo", "again": "Recomeçar", "again_sure": "Toque de novo para recomeçar",
        "ingredients": "Ingredientes", "steps": "Passos", "recipes": "Receitas", "edit": "Editar", "done": "Concluir",
        "open": "Abrir", "new": "Nova", "next": "A seguir", "all_done": "Está pronto", "back_to": "Voltar a",
        "stop": "Parar?", "sure": "Apagar?", "time_up": "Fim", "ready": "Pronto", "today": "Hoje",
        "yesterday": "Ontem", "started": "Começada", "web_page": "Página:",
        "not_scaled": "Tempos não ajustados", "not_scaled_long": "Tempos e formas não ajustados",
        "gone": "Essa receita já não existe. Partilhe-a de novo.",
        "none_yet": "Ainda não há receitas. Partilhe uma a partir do telemóvel.",
        "list_failed": "Não foi possível carregar as receitas.",
        "notice": "Receita",
        "blocked": "Este site bloqueia o Home Assistant. Abra a receita, selecione o texto e partilhe-o.",
        "unreadable": "O Home Assistant não conseguiu ler esta página. Abra a receita, selecione o texto e partilhe-o.",
        "no_recipe": "Não há nenhuma receita nesta página.",
        "ai_failed": "A IA não conseguiu ler esta receita. Tente partilhá-la de novo.",
        "as_on_site": "A IA não está disponível, por isso a receita aparece tal como está no site.",
        "no_display": "A receita foi guardada, mas o ecrã não a abriu.",
    },
}
