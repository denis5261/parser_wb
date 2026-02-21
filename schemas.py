from dataclasses import dataclass, field
from typing import Optional, Dict, Union


@dataclass
class WBCardSelectors:
    """
    Класс для хранения css селекторов для парсига карточки товара
    """
    page_check: str = "div.main__container"

    title: str = "h3.productTitle--J2W7I, h3.productTitle--lfc4o"

    seler: str = "span.productHeaderBrandText--ZdMBC, a.productHeaderBrand--UlsTx, a.sellerInfoButtonLink--RoLBz, a.productHeaderBrand--miXOZ"

    sizes: str = "ul.sizesList--EwFfe, div.resaleProductSizeRusNm--N6kmg"

    raiting: str = "b.user-opinion__rating-numb, ratingNumber--ZCvsj, span.productReviewRating--PD7fr"

    characteristics: str = 'section[data-testid="product_additional_information"]'

    reviews_count: str = "span.user-activity__count"

    price: str = "ins.priceBlockFinalPrice--iToZR, h2.soldOutProduct--vCzrv"

    expand_desc_btn: str = "button.btnDetail--im7UR" # описание

    description: str = "p.descriptionText--Jq9n2, div.mdDescriptionText--DSHhs, div.content--eEDxm, p.mo-typography_color_secondary" # контейнер с текстом описания


@dataclass
class CardData:
    url: str = ""
    article: str = ""
    name: str = ""
    price: Optional[Union[int, str]] = None
    description: str = ""
    images: str = ""
    # field(default_factory=dict) нужен для изменяемых типов данных в dataclass
    characteristics: Dict[str, str] = field(default_factory=dict)
    seller_name: str = ""
    seller_url: str = ""
    sizes: str = ""
    stock: Optional[int] = None  # oстатки по товару (суммарно)
    rating: Optional[Union[float, str]] = None
    reviews_count: Optional[int] = None  # Количество отзывов

    def to_dict(self):
        return {
            "url": self.url,
            "article": self.article,
            "name": self.name,
            "price": self.price,
            "description": self.description,
            "images": self.images,
            "characteristics": self.characteristics,
            "seller_name": self.seller_name,
            "seller_url": self.seller_url,
            "sizes": self.sizes,
            "stock": self.stock,
            "rating": self.rating,
            "reviews_count": self.reviews_count,
        }