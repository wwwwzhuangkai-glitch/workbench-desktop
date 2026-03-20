import os
import tempfile
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.package import Package
from app.schemas.package import PackageRead
from app.services.importer import import_zip
from typing import List

router = APIRouter(prefix="/api/packages", tags=["packages"])


@router.get("/", response_model=List[PackageRead])
async def list_packages(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Package).order_by(Package.subject.asc(), Package.imported_at.desc())
    )
    return result.scalars().all()


@router.get("/{package_id}", response_model=PackageRead)
async def get_package(package_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Package).where(Package.id == package_id))
    pkg = result.scalar_one_or_none()
    if not pkg:
        raise HTTPException(status_code=404, detail="Package not found")
    return pkg


@router.post("/import", response_model=PackageRead, status_code=201)
async def import_package(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    if not file.filename.endswith(".zip"):
        raise HTTPException(status_code=400, detail="Only .zip files are accepted")

    # Save upload to temp file
    with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        pkg = await import_zip(tmp_path, db)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Import failed: {str(e)}")
    finally:
        os.unlink(tmp_path)

    return pkg


@router.delete("/{package_id}", status_code=204)
async def delete_package(package_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Package).where(Package.id == package_id))
    pkg = result.scalar_one_or_none()
    if not pkg:
        raise HTTPException(status_code=404, detail="Package not found")
    await db.delete(pkg)
    await db.commit()
