"""Render the delivered local guide at PC/H5 widths; check real images and horizontal overflow."""
import asyncio,json
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/verification/engine-enhancement'

async def main():
 checks=[];errors=[]
 async with async_playwright() as p:
  browser=await p.chromium.launch(headless=True)
  for width in [1366,1920,390]:
   page=await browser.new_page(viewport={'width':width,'height':844 if width==390 else 900})
   page.on('pageerror',lambda e:errors.append(str(e)))
   await page.goto((ROOT.parent/'方案/引擎增强落地与使用说明.html').as_uri())
   await page.evaluate("document.documentElement.style.scrollBehavior='auto'")
   for figure in await page.locator('figure').all():await figure.scroll_into_view_if_needed()
   await page.wait_for_function("[...document.querySelectorAll('img')].every(i=>i.complete&&i.naturalWidth>0)")
   assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'),width
   missing=await page.locator('a[href^="#"]').evaluate_all("links=>links.map(a=>a.getAttribute('href')).filter(h=>!document.getElementById(h.slice(1)))")
   assert not missing,missing
   await page.evaluate('scrollTo(0,0)');await page.screenshot(path=str(OUT/f'delivery-guide-{width}.png'))
   checks.append({'width':width,'images':await page.locator('img').count(),'overflow':False,'anchorsValid':True})
   await page.close()
  await browser.close()
 (OUT/'delivery-guide-browser.json').write_text(json.dumps({'checks':checks,'errors':errors},indent=2),encoding='utf-8')
 print(json.dumps({'checks':checks,'errors':errors}));assert not errors

if __name__=='__main__':asyncio.run(main())
