from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from models.packages import createpackage
from controllers.packages import PackageControllers

router_package = APIRouter()

@router_package.post('/create', status_code=status.HTTP_201_CREATED)
async def createPack(data: createpackage):
    package_create = PackageControllers(
        name=data.name,
        price=data.price_tzs,
        description=data.description,
        sms_credits=data.sms_credits
    )
    result = await package_create.createPackage()
    return JSONResponse(status_code=201, content=result)

@router_package.get('/packs', status_code=status.HTTP_200_OK)
async def getAllPacks():
    get_packages = PackageControllers()
    result = await get_packages.getAllPackages()
    return JSONResponse(status_code=200, content=result)

@router_package.get('/packs/{id}', status_code=status.HTTP_200_OK)
async def getpackages(id: int):
    get_package = PackageControllers()
    result = await get_package.getPackageById(id)
    return JSONResponse(status_code=200, content=result)
