"""ProductTests: current route and data behavior."""
from decimal import Decimal
from hashlib import sha256
from gruk.database.connection import get_connection
from flask import url_for
from support import app, DatabaseTest, Page, read_rows


class ProductTests(DatabaseTest):
    def test_database_image_webp_negotiation_preserves_original_and_custom_blobs(self):
        original = bytes(read_rows('SELECT TOP 1 productImage FROM product WHERE productImage IS NOT NULL ORDER BY productId')[0][0])
        product_id, _, _ = self.create_product('browser image', Decimal('1'))
        def replace(data):
            connection = get_connection()
            try:
                connection.execute('UPDATE product SET productImage=? WHERE productId=?', data, product_id)
                connection.commit()
            finally:
                connection.close()
        replace(original)
        url = f'/displayImage?id={product_id}'
        variant = app.extensions['browser_image_variants'][sha256(original).hexdigest()]
        with self.client.get(url, headers={'Accept': 'image/webp,image/*;q=.8'}) as response:
            self.assertEqual(response.mimetype, 'image/webp')
            self.assertEqual(response.data, variant.read_bytes())
            self.assertIn('Accept', response.vary)
            tag = response.headers['ETag']
        for accept in ('image/png', 'image/webp;q=0,image/*;q=1'):
            response = self.client.get(url, headers={'Accept': accept})
            self.assertEqual(response.data, original)
            self.assertIn('Accept', response.vary)
        custom = b'\x89PNG\r\n\x1a\ncustom stored image'
        replace(custom)
        response = self.client.get(url, headers={'Accept': 'image/webp,image/png', 'If-None-Match': tag})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, 'image/png')
        self.assertEqual(response.data, custom)

    def test_product_details_and_both_image_sources(self):
        products = read_rows("SELECT TOP 1 productId, productName, productPrice, productDesc, "
                             "productImageURL, productImage FROM product "
                             "WHERE productImageURL IS NOT NULL AND productImage IS NOT NULL ORDER BY productId")
        self.assertTrue(products, "Load a product with both image methods before running the tests")
        product_id, name, price, description, image_url, image_data = products[0]
        listing = self.client.get("/listprod", query_string={"productName": name})
        self.assertIn(f"/product?id={product_id}", Page(listing).links)
        response = self.client.get("/product", query_string={"id": product_id})
        self.assertEqual(response.status_code, 200)
        page = Page(response)
        self.assertIn(name, page.text)
        if description:
            self.assertIn(" ".join(description.split()), page.text)
        file_url = image_url if image_url.startswith(("http://", "https://", "/")) else "/static/" + image_url
        if file_url.startswith('/static/'):
            with app.test_request_context():
                file_url = url_for('static', filename=file_url.removeprefix('/static/'))
        binary_url = f"/displayImage?id={product_id}"
        self.assertIn(file_url, page.images)
        self.assertIn(binary_url, page.images)
        # local URL images can be checked without depending on an outside server
        if file_url.startswith("/") and not file_url.startswith("//"):
            file_response = self.client.get(file_url)
            self.assertEqual(file_response.status_code, 200)
            self.assertTrue(file_response.mimetype.startswith("image/"))
            file_response.close()
        image = self.client.get(binary_url)
        self.assertEqual(image.status_code, 200)
        self.assertEqual(image.data, bytes(image_data))
        expected_type = "image/png" if bytes(image_data).startswith(b"\x89PNG") else "image/jpeg"
        self.assertEqual(image.mimetype, expected_type)
        self.assertIn("/listprod", page.links)
        cart_form = next(form for form in page.forms if form['action'] == '/addcart')
        self.assertEqual(cart_form['method'], 'post')
        self.assertEqual(self.client.post(cart_form['action'], data=cart_form['data']).status_code, 302)
        with self.client.session_transaction() as session:
            item = session["productList"][str(product_id)]
            self.assertEqual(item["name"], name)
            self.assertEqual(Decimal(str(item["price"])), price)


    def test_invalid_products_and_missing_images(self):
        product_id, name, price = self.create_product("no image", Decimal("1.23"))
        self.assertFalse(Page(self.client.get(f"/product?id={product_id}")).product_images)
        self.assertEqual(self.client.get(f"/displayImage?id={product_id}").status_code, 404)
        for route in ("/product", "/displayImage"):
            for value in ("", "abc", "0", "-1", "1.5", "2147483648", "1 OR 1=1"):
                with self.subTest(route=route, value=value):
                    self.assertEqual(self.client.get(route, query_string={"id": value}).status_code, 400)
            self.assertEqual(self.client.get(route, query_string={"id": 2147483647}).status_code, 404)
