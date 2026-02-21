import asyncio
import os
import re

from playwright.async_api import async_playwright

from config import wb_products_urls_filename_path, wb_parsed_goods_path
from schemas import WBCardSelectors, CardData
from utils import JsonBatchSaver


class WBParser:
    def __init__(self):
        self.main_url = "https://www.wildberries.ru"
        self.start_url = "https://www.wildberries.ru/catalog/0/search.aspx?search=%D0%BF%D0%B0%D0%BB%D1%8C%D1%82%D0%BE%20%D0%B8%D0%B7%20%D0%BD%D0%B0%D1%82%D1%83%D1%80%D0%B0%D0%BB%D1%8C%D0%BD%D0%BE%D0%B9%20%D1%88%D0%B5%D1%80%D1%81%D1%82%D0%B8"
        self.visited_urls = set()
        self.final_category_links = []
        self.timeout = 15000

        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None

    async def init_browser(self):
        """Запуск броузера"""
        print("Launch browser...")
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=False,
            args=["--start-maximized", '--disable-blink-features=AutomationControlled']
        )
        self.context = await self.browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        )
        self.page = await self.context.new_page()

    async def close_browser(self):
        """Для закрытия браузера"""
        if self.context: await self.context.close()
        if self.browser: await self.browser.close()
        if self.playwright: await self.playwright.stop()
        print("Browser closed")

    async def go_to_url(self, url):
        """Переход по url"""
        try:
            #print(f"Go to: {url}")
            await self.page.goto(url, wait_until="domcontentloaded")
            await asyncio.sleep(1)
        except Exception as e:
            print(f"Ошибка перехода по {url}: {e}")

    def generator_links(self, file_path, start_link=None):
        """Генератор ссылок для прохода по карточкам товаров"""
        with open(file_path, 'r', encoding='utf-8') as f:
            found = start_link is None
            for line in f:
                clean_link = line.strip()
                if not clean_link:
                    continue
                if not found:
                    if clean_link == start_link:
                        found = True
                    else:
                        continue
                yield clean_link

    async def get_goods_count(self):
        """Для получения общего числа товаров"""
        try:
            # ждем появления элемента с количеством
            count_element = await self.page.wait_for_selector('span.searching-results__count', timeout=self.timeout)

            if count_element:
                raw_text = await count_element.inner_text()
                clean_number_str = re.sub(r'\D', '', raw_text)

                if clean_number_str:
                    total_goods = int(clean_number_str)
                    print(f"Всего продуктов в категории: {total_goods}")
                else:
                    print("Не удалось извлечь число продуктов")
                    total_goods = 0
                return total_goods
        except Exception as e:
            print(f"Не удалось найти количество товаров: {e}")
            total_goods = 0
            return total_goods

    async def scroll_page(self):
        print("scroll...")
        step_count = 5
        for _ in range(step_count):
            await self.page.mouse.wheel(0, 300)

        await asyncio.sleep(1)

    async def extract_links(self):
        """Собирает ссылки с прогруженной страницы"""
        return await self.page.evaluate("""
                    () => {
                        const anchors = Array.from(document.querySelectorAll('a.product-card__link, a.j-card-link'));
                        return anchors.map(a => a.href);
                    }
                """)

    async def parse_search_results(self):
        """Для сбора всех ссылок"""

        await self.init_browser()
        await self.go_to_url(self.start_url)

        #await asyncio.sleep(2)
        await self.page.wait_for_selector('div.catalog-page', timeout=self.timeout)

        total_expected = await self.get_goods_count()
        if total_expected == 0:
            print("Счетчик товаров не найден")
            total_expected = 100000
        else:
            print(f"Ожидаем собрать около {total_expected} товаров.")

        if self.page.url != self.start_url:
            await self.go_to_url(self.start_url)

        scraped_links = set()
        no_change_count = 0
        max_no_change = 5  # попыток докрутить до конца, если высота не меняется

        if os.path.exists(wb_products_urls_filename_path):
            with open(wb_products_urls_filename_path, 'r', encoding='utf-8') as f:
                for line in f:
                    link = line.strip()
                    if link:
                        scraped_links.add(link)
                print(f"Загружено {len(scraped_links)} ссылок из файла")


        last_total_height = await self.page.evaluate("document.body.scrollHeight")

        try:
            while True:

                current_links = await self.extract_links()

                new_batch = []
                for link in current_links:
                    if link not in scraped_links:
                        scraped_links.add(link)
                        new_batch.append(link)
                        self.final_category_links.append(link)

                if new_batch:
                    print(f"Подгрузилось {len(new_batch)} новых. Всего: {len(scraped_links)}")
                    no_change_count = 0

                    with open(wb_products_urls_filename_path, 'a', encoding='utf-8') as f:
                        f.write('\n'.join(new_batch) + '\n')

                if len(scraped_links) >= total_expected:
                    print("Достигнуто ожидаемое количество товаров.")
                    break

                await self.scroll_page()

                new_total_height = await self.page.evaluate("document.body.scrollHeight")
                current_scroll_y = await self.page.evaluate("window.scrollY + window.innerHeight")

                if new_total_height > last_total_height:
                    last_total_height = new_total_height
                    no_change_count = 0
                else:

                    if current_scroll_y >= new_total_height - 100:
                        no_change_count += 1
                        print(f"Конец страницы, высота не растет: {no_change_count}/{max_no_change}")

                        if no_change_count >= max_no_change:
                            print("Скролл завершен.")
                            break
                    else:
                        no_change_count = 0

        except Exception as e:
            print(f"Критическая ошибка: {e}")
            await self.page.screenshot(path="error_wb_infinite.png")

        finally:
            print(f"Итого собрано уникальных ссылок: {len(scraped_links)}")
            await self.close_browser()

    async def parse_products_from_file(self, file_path, json_output_path):
        """
        Последовательно парсит товары по ссылкам из файла WB_products_url.txt
        """

        json_saver = JsonBatchSaver(json_output_path, batch_size=10)

        await self.init_browser()

        try:
            for i, url in enumerate(self.generator_links(file_path), 1):
                card = await self.parse_card(url)
                if card:
                    await json_saver.add_product(card.to_dict())
                await asyncio.sleep(0.5)

        except Exception as e:
            print(f"Ошибка в цикле парсинга файла: {e}")

        finally:
            await self.close_browser()


    async def parse_card(self, product_url):
        """Сбор всей информации о товаре"""

        selectors = WBCardSelectors()
        card = CardData(url=product_url)

        if not self.page:
            await self.init_browser()

        try:
            await self.go_to_url(product_url)

            try:
                await self.page.wait_for_selector(selectors.page_check, timeout=self.timeout)
            except Exception:
                print(f"Couldn't upload card: {product_url}")
                return None


            # название
            try:
                title_el = self.page.locator(selectors.title).first
                if await title_el.count() > 0:
                    card.name = await title_el.inner_text()
                else:
                    card.name = await self.page.locator("h3").inner_text()
            except Exception as e:
                print(f"Error getting name for {product_url}: {e}")

            try:
                card.article = re.sub(r'\D', '', product_url)
            except Exception as e:
                print(f"Error when extracting the article for {product_url}: {e}")

            # цена
            try:
                price_el = self.page.locator(selectors.price).first
                raw_price = await price_el.inner_text()
                clean_price = re.sub(r'\D', '', raw_price)
                if clean_price:
                    card.price = int(clean_price)
                else:
                    card.price = str(raw_price).replace('\xa0', ' ')
            except Exception as e:
                print(f"Error getting price for {product_url}: {e}")

            # селлер с сылкой
            try:
                seler_el = self.page.locator(selectors.seler).first
                seller_name = await seler_el.inner_text()
                if '\n' in seller_name:
                    seller_name = str(seller_name).split('\n')[0]
                card.seller_name = seller_name
                card.seller_url = self.main_url + str(await seler_el.get_attribute("href"))
            except Exception as e:
                print(f"Error gettin seller for {product_url}: {e}")

            # колл. оценок
            try:
                reviews_el = self.page.locator(selectors.reviews_count).first
                rev_text = await reviews_el.inner_text()
                clean_rev = re.sub(r'\D', '', rev_text)
                card.reviews_count = clean_rev
            except Exception as e:
                print(f"Error gettin seller for {product_url}: {e}")


            # размеры
            try:
                sizes_el = self.page.locator(selectors.sizes).first
                raw_sizes = await sizes_el.inner_text()
                #clean_sizes = re.findall(r'\d+', raw_sizes)
                matches = re.findall(r'[\d+]+(?:-[\d+]+)?', raw_sizes, re.IGNORECASE)
                unique_sizes = sorted(list(set(matches)))
                clean_sizes = [s for s in unique_sizes if s]
                card.sizes = ', '.join(clean_sizes)
            except Exception as e:
                print(f"Error getting sizes for {product_url}: {e}")

            # рейтинг
            try:
                raiting_el = self.page.locator(selectors.raiting).first

                raw_text = await raiting_el.inner_text()
                raw_text = raw_text.strip()

                try:
                    card.rating = float(str(raw_text).strip().split('·')[0].replace(',','.').strip())
                except ValueError:
                    card.rating = raw_text or 0.0

            except Exception as e:
                print(f"Error getting rating for {product_url}: {e}")
                card.rating = 0.0


            # изображения
            try:
                images_list = await self.page.evaluate("""
                                () => {
                                    const images = Array.from(document.querySelectorAll('.photo-view__item img, .swiper-slide img'));

                                    return images
                                        .map(img => img.src)
                                }
                            """)

                card.images = ", ".join(images_list)

            except Exception as e:
                print(f"Image collection error for {product_url}: {e}")

            # разворачиваем описание
            try:
                expand_btn = self.page.locator("button, a, span").filter(
                    has_text=re.compile(r"Характеристики и описание|Все характеристики")
                ).first

                if await expand_btn.count() > 0 and await expand_btn.is_visible():
                    #await expand_btn.scroll_into_view_if_needed()
                    await expand_btn.click()

                try:
                    await self.page.wait_for_selector(selectors.description, timeout=self.timeout)
                except Exception as e:
                    print(f"Couldn't load description for {product_url}: {e}")

                characteristics_el = await self.page.locator(f'{selectors.characteristics} tr').all()
                for row in characteristics_el:
                    key_el = row.locator('th').first
                    val_el = row.locator('td').first

                    if await key_el.count() > 0 and await val_el.count() > 0:
                        key = str(await key_el.inner_text()).strip()
                        val = str(await val_el.inner_text()).strip()

                        if key and val:
                            card.characteristics[key] = val


                # описание
                desc_el = self.page.locator(selectors.description)

                if await desc_el.count() > 0:
                    texts = await desc_el.all_inner_texts()
                    card.description = "\n".join(texts).strip()
                else:
                    card.description = ""

            except Exception as e:
                print(f"Error in getting description for {product_url}: {e}")

            print(card.to_dict())

            return card

        except Exception as e:
            print(f"Error in parse card: {product_url}: {e}")
            return None

if __name__ == "__main__":
    parser = WBParser()
    #asyncio.run(parser.parse_search_results())
    #result = asyncio.run(parser.parse_card(product_url='https://www.wildberries.ru/catalog/720579686/detail.aspx'))
    asyncio.run(parser.parse_products_from_file(wb_products_urls_filename_path,
                                                json_output_path=wb_parsed_goods_path))
