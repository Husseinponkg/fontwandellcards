from fastapi import APIRouter, HTTPException, status

from controllers.packages import PackageControllers
from models.packages import createpackage

router_package = APIRouter()


@router_package.post('/create', status_code=status.HTTP_201_CREATED)
async def createPack(data: createpackage):
    package_create = PackageControllers(
        name=data.name,
        price_tzs=data.price_tzs,
        description=data.description,
        sms_credits=data.sms_credits,
        whatsapp_credits=data.whatsapp_credits,
        email_credits=data.email_credits,
        is_active=data.is_active,
        created_by_admin_id=data.created_by_admin_id,
    )
    return await package_create.createPackage()


@router_package.get('/packs', status_code=status.HTTP_200_OK)
async def get_all_packages():
    controller = PackageControllers()
    return await controller.getAllPackages()


@router_package.get('/packs/{package_id}', status_code=status.HTTP_200_OK)
async def get_package(package_id: int):
    controller = PackageControllers()
    return await controller.getPackageById(package_id)


@router_package.delete('/delete/{package_id}', status_code=status.HTTP_200_OK)
async def delete_package(package_id: int):
    controller = PackageControllers()
    return await controller.deletePackage(package_id)