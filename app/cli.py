import asyncio
from app.agent import ProjectAgent
from app.seed import seed_database
from app.conversation import remember

async def main():
    seed_database(); print("AI Project Assistant. Введите запрос, Ctrl+C для выхода."); agent=ProjectAgent(); pending=None; history=[]; active_client=None
    while True:
        try:
            text=input("> ").strip().lower()
            if pending and text in {"да","yes","y"}: answer=await agent.confirm(pending,"cli:local"); pending=None
            elif pending and text in {"нет","no","n"}: answer=agent.cancel(pending,"cli:local"); pending=None
            else:
                answer=await agent.reply(text,"cli:local",history,active_client)
                active_client=agent.resolved_client or active_client
                pending=answer.rsplit("Код подтверждения: ",1)[-1] if "Код подтверждения: " in answer else None
            history=remember(history,text,answer)
            print("\n"+answer)
        except (EOFError,KeyboardInterrupt): print("\nДо свидания."); return
if __name__=="__main__": asyncio.run(main())
