import argparse, os, yaml, sys
from agents.controller import agent

def load_cfg(path: str):
    if path and os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}

def chat_repl(base_dir: str, tenant_id: str, cfg: dict, memory_kind: str):
    """Interactive chat REPL mode"""
    class _Mem: 
        def __init__(self, kind):
            self.kind = kind
    
    mem = _Mem(memory_kind)
    
    print(f"Chat mode for tenant {tenant_id} (memory: {memory_kind})")
    print("Commands: /clear, /mode buffer, /mode summary, /exit")
    print("-" * 50)
    
    while True:
        try:
            user_input = input(f"{tenant_id}> ").strip()
            
            if not user_input:
                continue
                
            # Handle commands
            if user_input == "/exit":
                print("Goodbye!")
                break
            elif user_input == "/clear":
                # Call clear_memory.py
                import subprocess
                result = subprocess.run([sys.executable, "app/clear_memory.py", "--tenant", tenant_id], 
                                      capture_output=True, text=True)
                print(result.stdout.strip())
                continue
            elif user_input == "/mode buffer":
                mem.kind = "buffer"
                print("Memory mode switched to buffer")
                continue
            elif user_input == "/mode summary":
                mem.kind = "summary"
                print("Memory mode switched to summary")
                continue
            
            # Process query
            response = agent(base_dir, tenant_id, user_input, cfg, memory=mem)
            print(response)
            print("-" * 50)
            
        except KeyboardInterrupt:
            print("\nGoodbye!")
            break
        except EOFError:
            print("\nGoodbye!")
            break

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--tenant", required=True, help="U1, U2, U3, U4")
    p.add_argument("--query", help="Single query (not used in chat mode)")
    p.add_argument("--config", default="config.yaml")
    p.add_argument("--memory", choices=["buffer","summary"], default="summary")
    p.add_argument("--chat", action="store_true", help="Enable chat REPL mode")
    args = p.parse_args()

    cfg = load_cfg(args.config)
    base_dir = os.path.dirname(os.path.dirname(__file__))

    if args.chat:
        # Chat REPL mode
        chat_repl(base_dir, args.tenant, cfg, args.memory)
    else:
        # Single-turn mode
        if not args.query:
            print("Error: --query is required for single-turn mode")
            sys.exit(1)
        
        class _Mem: 
            def __init__(self, kind):
                self.kind = kind
        
        mem = _Mem(args.memory)
        print(agent(base_dir, args.tenant, args.query, cfg, memory=mem))

if __name__ == "__main__":
    main()
