import aiohttp
import asyncio
import json

async def test_terabox(share_id: str):
    # Reverting to terabox.com but using mobile-style API call
    api_url = f"https://www.terabox.com/api/shorturlinfo?app_id=250528&shorturl={share_id}&root=1"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1",
        "Accept": "application/json, text/plain, */*",
        "Referer": f"https://www.terabox.com/wap/share/filelist?surl={share_id}",
        "X-Requested-With": "XMLHttpRequest"
    }
    
    print(f"Testing API URL: {api_url}")
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(api_url, headers=headers, timeout=aiohttp.ClientTimeout(total=20)) as resp:
                print(f"Status: {resp.status}")
                text = await resp.text()
                try:
                    data = json.loads(text)
                    print(f"Parsed JSON: {json.dumps(data, indent=2)}")
                except:
                    print(f"Failed to parse JSON. Raw response: {text[:200]}...")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    import sys
    sid = sys.argv[1] if len(sys.argv) > 1 else "1-vR-Vp_9xY6k4D-S_5YfAg"
    asyncio.run(test_terabox(sid))
