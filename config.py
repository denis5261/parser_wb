import os

tmp_dir = 'tmp_dir'
if not os.path.exists(tmp_dir):
    os.makedirs(tmp_dir)


wb_products_urls_filename_path = os.path.join(tmp_dir, 'WB_products_url.txt')
wb_parsed_goods_path = os.path.join(tmp_dir, 'parsed_goods.json')